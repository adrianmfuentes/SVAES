"""
Unit tests for service layer — branch coverage across all use cases.
Técnica: Branch Coverage (ISO 29119-4)
"""

import os
import sys
import pytest
import logging
from datetime import datetime
from typing import Any, Dict
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID, uuid4
from features.identity.domain.user import User

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("JWT_SECRET_KEY", "base-choice-test-secret-key-32-ch!")
os.environ.setdefault("JWT_ALGORITHM", "HS256")
os.environ.setdefault("JWT_EXPIRE_MINUTES", "60")
os.environ.setdefault("ALLOWED_ORIGINS", "*")
os.environ.setdefault("ENCRYPTION_KEY", "g7vylajG0IOM0hvMbCNcVWN7G9l1oIF_pHFIj5uO5m8=") # NOSONAR
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("CELERY_BROKER_URL", "redis://localhost:6379/0")
os.environ.setdefault("CELERY_RESULT_BACKEND", "redis://localhost:6379/0")
os.environ.setdefault("ENGINE_URL", "http://localhost:8081")
os.environ.setdefault("ENGINE_API_KEY", "test-key")
os.environ.setdefault("ADMIN_EMAIL", "admin@test.local")
os.environ.setdefault("ADMIN_PASSWORD", "admin-test-pass")

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "api", "src"))

from croniter import croniter
from features.connectors.infrastructure.gateways import create_registered_connector_registry
from features.connectors.infrastructure.gateways.artifact_probe import HttpConnectorArtifactProbe
from features.identity.infrastructure.gateways.totp import PyotpTotpService, SvgQrRenderer
from features.notifications.infrastructure.gateways.outbound_webhook_sender import send_outbound_notification
from shared.infrastructure.audit_db import get_audit_logger
from shared.infrastructure.fernet_encryptor import FernetCredentialEncryptor
from shared.infrastructure.config import settings

pytestmark = pytest.mark.unit


@pytest.fixture
def credential_encryptor():
    return FernetCredentialEncryptor(settings.encryption_key)

_VALID_FERNET_KEY = "g7vylajG0IOM0hvMbCNcVWN7G9l1oIF_pHFIj5uO5m8=" # NOSONAR


# ── helpers ──────────────────────────────────────────────────────────────────

def _make_user(
    *,
    is_active: bool = True,
    failed_attempts: int = 0,
    locked_until: datetime | None = None,
    totp_enabled: bool = False,
    totp_secret: str | None = None,
    role=None,
    organization_id: UUID | None = None,
) -> User:
    from shared.domain.enums import UserRole
    return User(
        id=uuid4(),
        email="test@example.com",
        hashed_password="hashed",
        display_name="Test User",
        role=role or UserRole.U2,
        is_active=is_active,
        failed_login_attempts=failed_attempts,
        locked_until=locked_until,
        totp_enabled=totp_enabled,
        totp_secret=totp_secret,
        organization_ids=[organization_id] if organization_id else [],
    )


def _make_release(status=None):
    from features.projects_releases.domain.release import Release
    from shared.domain.enums import ReleaseStatus
    return Release(
        id=uuid4(),
        name="v1.0.0",
        version="1.0.0",
        project_id=uuid4(),
        profile_id=uuid4(),
        created_by=uuid4(),
        status=status or ReleaseStatus.BORRADOR,
        artifacts=[],
    )


# ── AuthService ───────────────────────────────────────────────────────────────

class TestAuthService:
    @pytest.fixture
    def repos(self):
        return AsyncMock(), MagicMock(), MagicMock()

    @pytest.fixture
    def svc(self, repos):
        from features.identity.application.use_cases.auth_service import AuthService
        user_repo, token_svc, pw_hasher = repos
        return AuthService(user_repo, token_svc, pw_hasher, audit_logger=get_audit_logger(), totp_service=PyotpTotpService(), qr_renderer=SvgQrRenderer()), user_repo, token_svc, pw_hasher

    async def test_authenticate_max_attempts_exceeded_locks_account(self, svc):
        """Branch: failed_login_attempts >= MAX_LOGIN_ATTEMPTS → lockout + ValidationError"""
        service, user_repo, *_ = svc
        user = _make_user(failed_attempts=5)
        user_repo.get_by_email = AsyncMock(return_value=user)
        user_repo.update = AsyncMock(return_value=user)
        from shared.domain.exceptions import ValidationError
        with pytest.raises(ValidationError, match="bloqueada"):
            await service.authenticate("x@x.com", "pw")
        user_repo.update.assert_awaited()
        assert user.failed_login_attempts == 0
        assert user.locked_until is not None

    async def test_authenticate_wrong_password_increments_counter(self, svc):
        """Branch: password hash mismatch → increment failed_attempts + ValidationError"""
        service, user_repo, _, pw_hasher = svc
        user = _make_user(failed_attempts=0)
        user_repo.get_by_email = AsyncMock(return_value=user)
        user_repo.update = AsyncMock(return_value=user)
        pw_hasher.verify_password = MagicMock(return_value=False)
        from shared.domain.exceptions import ValidationError
        with pytest.raises(ValidationError, match="inválidas"):
            await service.authenticate("x@x.com", "wrong")
        assert user.failed_login_attempts == 1

    async def test_authenticate_success_resets_counter(self, svc):
        """Branch: success with prior failed attempts → reset counter"""
        service, user_repo, token_svc, pw_hasher = svc
        user = _make_user(failed_attempts=2)
        user_repo.get_by_email = AsyncMock(return_value=user)
        user_repo.update = AsyncMock(return_value=user)
        pw_hasher.verify_password = MagicMock(return_value=True)
        token_svc.create_access_token = MagicMock(return_value="access")
        token_svc.create_refresh_token = MagicMock(return_value="refresh")
        result = await service.authenticate("x@x.com", "right")
        assert user.failed_login_attempts == 0
        assert result.tokens is not None

    async def test_verify_totp_wrong_code_raises(self, svc):
        """Branch: totp.verify returns False → ValidationError + increment"""
        import pyotp
        service, user_repo, token_svc, _ = svc
        secret = pyotp.random_base32()
        user = _make_user(totp_enabled=True, totp_secret=secret)
        user_repo.get_by_id = AsyncMock(return_value=user)
        user_repo.update = AsyncMock(return_value=user)
        token_svc.verify_totp_pending_token = MagicMock(return_value=user.id)
        from shared.domain.exceptions import ValidationError
        with pytest.raises(ValidationError, match="Código 2FA inválido"):
            await service.verify_totp("tok", "000000")
        assert user.failed_login_attempts == 1

    async def test_verify_totp_valid_code_returns_tokens(self, svc):
        """Branch: valid TOTP code → tokens returned"""
        import pyotp
        service, user_repo, token_svc, _ = svc
        secret = pyotp.random_base32()
        code = pyotp.TOTP(secret).now()
        user = _make_user(totp_enabled=True, totp_secret=secret, failed_attempts=1)
        user_repo.get_by_id = AsyncMock(return_value=user)
        user_repo.update = AsyncMock(return_value=user)
        token_svc.verify_totp_pending_token = MagicMock(return_value=user.id)
        token_svc.create_access_token = MagicMock(return_value="a")
        token_svc.create_refresh_token = MagicMock(return_value="r")
        result = await service.verify_totp("tok", code)
        assert result.tokens is not None
        assert user.failed_login_attempts == 0

    async def test_setup_totp_no_secret_generates_new(self, svc):
        """Branch: user has no secret → generate new"""
        service, user_repo, *_ = svc
        user = _make_user(totp_secret=None, totp_enabled=False)
        user_repo.get_by_id = AsyncMock(return_value=user)
        user_repo.update = AsyncMock(return_value=user)
        mock_qr = MagicMock()
        mock_qr.save = MagicMock(side_effect=lambda buf, **kw: buf.write(b"<svg/>"))
        with patch("segno.make_qr", return_value=mock_qr):
            result = await service.setup_totp(user.id)
        assert result.secret is not None
        assert result.qr_data_url.startswith("data:image/svg+xml")

    async def test_enable_totp_valid_code_enables(self, svc):
        """Branch: valid code → totp_enabled set to True"""
        import pyotp
        service, user_repo, *_ = svc
        secret = pyotp.random_base32()
        code = pyotp.TOTP(secret).now()
        user = _make_user(totp_enabled=False, totp_secret=secret)
        user_repo.get_by_id = AsyncMock(return_value=user)
        user_repo.update = AsyncMock(return_value=user)
        await service.enable_totp(user.id, code)
        assert user.totp_enabled is True

    async def test_disable_totp_valid_code_disables(self, svc):
        """Branch: valid code → totp_enabled=False, totp_secret=None"""
        import pyotp
        service, user_repo, *_ = svc
        secret = pyotp.random_base32()
        code = pyotp.TOTP(secret).now()
        user = _make_user(totp_enabled=True, totp_secret=secret)
        user_repo.get_by_id = AsyncMock(return_value=user)
        user_repo.update = AsyncMock(return_value=user)
        await service.disable_totp(user.id, code)
        assert user.totp_enabled is False
        assert user.totp_secret is None

    async def test_refresh_access_token_valid_returns_new_tokens(self, svc):
        """Branch: valid refresh token → new AuthTokens"""
        service, user_repo, token_svc, _ = svc
        token_svc.is_refresh_token = MagicMock(return_value=True)
        user = _make_user()
        payload = MagicMock()
        payload.user_id = user.id
        payload.role = "U2"
        payload.email = user.email
        payload.token_version = 0
        token_svc.decode_refresh_token = MagicMock(return_value=payload)
        user_repo.get_by_id = AsyncMock(return_value=user)
        token_svc.create_access_token = MagicMock(return_value="new-access")
        token_svc.create_refresh_token = MagicMock(return_value="new-refresh")
        result = await service.refresh_access_token("tok")
        assert result is not None
        assert result.access_token == "new-access"

    async def test_logout_blacklists_token(self, svc):
        """Branch: logout calls blacklist_token"""
        service, _, token_svc, _ = svc
        token_svc.blacklist_token = MagicMock()
        await service.logout(uuid4(), "tok")
        token_svc.blacklist_token.assert_called_once()


# ── UserService ───────────────────────────────────────────────────────────────

class TestUserService:
    @pytest.fixture
    def svc(self):
        from features.identity.application.use_cases.user_service import UserService
        user_repo = AsyncMock()
        org_repo = AsyncMock()
        pw_hasher = MagicMock()
        return UserService(user_repo, org_repo, pw_hasher, audit_logger=get_audit_logger()), user_repo, org_repo, pw_hasher

    async def test_update_profile_updates_display_name(self, svc):
        """Branch: display_name is not None → update"""
        service, user_repo, *_ = svc
        user = _make_user()
        user_repo.get_by_id = AsyncMock(return_value=user)
        user_repo.update = AsyncMock(return_value=user)
        await service.update_profile(user.id, "New Name")
        assert user.display_name == "New Name"

    async def test_change_password_success_returns_true(self, svc):
        """Branch: valid current password → update and return True"""
        service, user_repo, _, pw_hasher = svc
        user = _make_user()
        user_repo.get_by_id = AsyncMock(return_value=user)
        user_repo.update = AsyncMock(return_value=user)
        pw_hasher.verify_password = MagicMock(return_value=True)
        pw_hasher.hash_password = MagicMock(return_value="new-hash")
        result = await service.change_password(user.id, "correct", "new")
        assert result is True

    async def test_invite_user_existing_without_org_joins(self, svc):
        """Branch: existing user has no org → assign to org"""
        service, user_repo, org_repo, _ = svc
        org = MagicMock()
        org_repo.get_by_id = AsyncMock(return_value=org)
        existing = _make_user()
        user_repo.get_by_email = AsyncMock(return_value=existing)
        user_repo.update = AsyncMock(return_value=existing)
        from shared.domain.enums import UserRole
        result = await service.invite_user(uuid4(), existing.email, UserRole.U2, uuid4())
        assert result == existing

    async def test_update_user_role_success(self, svc):
        """Branch: valid non-owner user → role updated"""
        service, user_repo, org_repo, _ = svc
        org_id = uuid4()
        user = _make_user(organization_id=org_id)
        org = MagicMock()
        org.owner_id = uuid4()
        user_repo.get_by_id = AsyncMock(return_value=user)
        org_repo.get_by_id = AsyncMock(return_value=org)
        user_repo.update = AsyncMock(return_value=user)
        from shared.domain.enums import UserRole
        result = await service.update_user_role(user.id, org_id, UserRole.U2, uuid4())
        assert result == user

    async def test_create_user_success(self, svc):
        """Branch: no existing user → create and return"""
        service, user_repo, _, pw_hasher = svc
        user_repo.get_by_email = AsyncMock(return_value=None)
        new_user = _make_user()
        user_repo.create = AsyncMock(return_value=new_user)
        pw_hasher.hash_password = MagicMock(return_value="h")
        from shared.domain.enums import UserRole
        result = await service.create_user("new@x.com", "name", "pass", UserRole.U2)
        assert result is not None

    async def test_activate_user_sets_active(self, svc):
        """Branch: user found → is_active=True"""
        service, user_repo, *_ = svc
        user = _make_user(is_active=False)
        user_repo.get_by_id = AsyncMock(return_value=user)
        user_repo.update = AsyncMock(return_value=user)
        result = await service.activate_user(user.id)
        assert user.is_active is True

    async def test_deactivate_user_sets_inactive(self, svc):
        """Branch: user found → is_active=False"""
        service, user_repo, *_ = svc
        user = _make_user()
        user_repo.get_by_id = AsyncMock(return_value=user)
        user_repo.update = AsyncMock(return_value=user)
        await service.deactivate_user(user.id, uuid4())
        assert user.is_active is False

    async def test_list_all_users_with_role_filter(self, svc):
        """Branch: role is not None → filter by role"""
        service, user_repo, *_ = svc
        from shared.domain.enums import UserRole
        users = [_make_user(role=UserRole.U2), _make_user(role=UserRole.U4)]
        user_repo.list_all = AsyncMock(return_value=users)
        result = await service.list_all_users(role=UserRole.U2)
        assert all(u.role == UserRole.U2 for u in result)

# ── CreateReleaseUseCase ──────────────────────────────────────────────────────

class TestReleaseServiceUnit:
    @pytest.fixture
    def svc(self):
        from features.projects_releases.application.use_cases.release_service import CreateReleaseUseCase
        rel_repo = AsyncMock()
        proj_repo = AsyncMock()
        prof_repo = AsyncMock()
        return CreateReleaseUseCase(rel_repo, proj_repo, prof_repo, audit_logger=get_audit_logger()), rel_repo, proj_repo, prof_repo

    async def test_create_release_with_valid_profile_success(self, svc):
        """Branch: project has profile_id + profile exists → success"""
        service, rel_repo, proj_repo, prof_repo = svc
        profile = MagicMock()
        project = MagicMock()
        project.organization_id = uuid4()
        project.profile_id = uuid4()
        project.is_archived = False
        proj_repo.get_by_id = AsyncMock(return_value=project)
        prof_repo.get_by_id = AsyncMock(return_value=profile)
        rel_repo.create = AsyncMock()
        result = await service.create_release("name", "1.0.0", uuid4(), uuid4())
        assert result.name == "name"

    async def test_update_release_partial_fields(self, svc):
        """Branch: only name and description provided → update"""
        service, rel_repo, *_ = svc
        rel = _make_release()
        rel_repo.get_by_id = AsyncMock(return_value=rel)
        rel_repo.update = AsyncMock(return_value=rel)
        result = await service.update_release(rel.id, name="new", description="desc")
        assert result.name == "new"

    async def test_add_artifact_appends_and_updates(self, svc):
        """Branch: release found → artifact appended"""
        service, rel_repo, *_ = svc
        rel = _make_release()
        rel_repo.get_by_id = AsyncMock(return_value=rel)
        rel_repo.update = AsyncMock(return_value=rel)
        artifact = await service.add_artifact(rel.id, uuid4(), "JIRA", "TICKET", "J-1")
        assert len(rel.artifacts) == 1
        assert artifact.external_ref == "J-1"

    async def test_restore_release_archived_succeeds(self, svc):
        """Branch: ARCHIVADA → status set to BORRADOR"""
        service, rel_repo, *_ = svc
        from shared.domain.enums import ReleaseStatus
        rel = _make_release(status=ReleaseStatus.ARCHIVADA)
        rel_repo.get_by_id = AsyncMock(return_value=rel)
        rel_repo.update = AsyncMock(return_value=rel)
        await service.restore_release(rel.id)
        assert rel.status == ReleaseStatus.BORRADOR

# ── OrganizationService ───────────────────────────────────────────────────────

class TestOrganizationService:
    @pytest.fixture
    def svc(self):
        from features.organizations.application.use_cases.organization_service import OrganizationService
        org_repo = AsyncMock()
        proj_repo = AsyncMock()
        user_repo = AsyncMock()
        return OrganizationService(org_repo, proj_repo, user_repo, audit_logger=get_audit_logger()), org_repo, proj_repo, user_repo

    async def test_create_project_success(self, svc):
        """Branch: org found → project created"""
        service, org_repo, proj_repo, _ = svc
        org_repo.get_by_id = AsyncMock(return_value=MagicMock())
        project = MagicMock()
        proj_repo.create = AsyncMock(return_value=project)
        result = await service.create_project(uuid4(), "name", "desc", uuid4())
        assert result == project

    async def test_archive_project_success(self, svc):
        """Branch: project found → is_archived=True"""
        service, _, proj_repo, _ = svc
        project = MagicMock()
        project.organization_id = uuid4()
        project.name = "test"
        proj_repo.get_by_id = AsyncMock(return_value=project)
        proj_repo.update = AsyncMock(return_value=project)
        await service.archive_project(uuid4())
        assert project.is_archived is True

    async def test_update_project_with_valid_profile_success(self):
        """Branch: profile_id provided and exists → profile_id updated"""
        from features.organizations.application.use_cases.organization_service import OrganizationService
        org_repo, proj_repo, user_repo, profile_repo = AsyncMock(), AsyncMock(), AsyncMock(), AsyncMock()
        service = OrganizationService(org_repo, proj_repo, user_repo, profile_repo, audit_logger=get_audit_logger())
        project = MagicMock()
        project.organization_id = uuid4()
        proj_repo.get_by_id = AsyncMock(return_value=project)
        proj_repo.update = AsyncMock(return_value=project)
        profile_repo.get_by_id = AsyncMock(return_value=MagicMock())
        new_profile_id = uuid4()
        await service.update_project(uuid4(), profile_id=new_profile_id)
        assert project.profile_id == new_profile_id

    async def test_restore_organization_success(self, svc):
        """Branch: org found → is_active=True"""
        service, org_repo, *_ = svc
        org = MagicMock()
        org_repo.get_by_id = AsyncMock(return_value=org)
        org_repo.update = AsyncMock(return_value=org)
        result = await service.restore_organization(uuid4())
        assert org.is_active is True

    async def test_delete_organization_success(self, svc):
        """Branch: org found → delete called"""
        service, org_repo, *_ = svc
        org_id = uuid4()
        org = MagicMock()
        org.name = "test-org"
        org_repo.get_by_id = AsyncMock(return_value=org)
        org_repo.delete = AsyncMock()
        await service.delete_organization(org_id)
        org_repo.delete.assert_awaited_once_with(org_id)


# ── NotificationService ───────────────────────────────────────────────────────

class TestNotificationService:
    @pytest.fixture
    def svc(self):
        from features.notifications.application.use_cases.notification_service import NotificationService
        repo = AsyncMock()
        return NotificationService(repo, audit_logger=get_audit_logger(), send_notification=send_outbound_notification), repo

    async def test_list_channels_returns_all_types(self, svc):
        """Branch: some channels configured, some not → result has all 3 types"""
        service, repo = svc
        from features.notifications.domain.notification_channel import NotificationChannel
        ch = NotificationChannel(
            organization_id=uuid4(),
            channel_type="EMAIL",
            enabled=True,
            config_data={"to": "x@x.com"},
        )
        repo.list_channels = AsyncMock(return_value=[ch])
        result = await service.list_channels(uuid4())
        assert len(result) == 4
        configured = [r for r in result if r["configured"]]
        assert len(configured) == 1

    async def test_configure_channel_success(self, svc):
        """Branch: valid channel_type → channel created"""
        service, repo = svc
        from features.notifications.domain.notification_channel import NotificationChannel
        ch = NotificationChannel(organization_id=uuid4(), channel_type="EMAIL", enabled=True)
        repo.create_channel = AsyncMock(return_value=ch)
        result = await service.configure_channel(uuid4(), "EMAIL", True, {"x": 1})
        assert result.channel_type == "EMAIL"

    async def test_update_channel_updates_fields(self, svc):
        """Branch: both enabled and config_data provided → both updated"""
        service, repo = svc
        from features.notifications.domain.notification_channel import NotificationChannel
        ch = NotificationChannel(organization_id=uuid4(), channel_type="SLACK", enabled=False)
        repo.get_channel_by_id = AsyncMock(return_value=ch)
        repo.update_channel = AsyncMock(return_value=ch)
        await service.update_channel(ch.id, enabled=True, config_data={"url": "x"})
        assert ch.enabled is True
        assert ch.config_data == {"url": "x"}

    async def test_delete_channel_success(self, svc):
        """Branch: channel found → deleted"""
        service, repo = svc
        from features.notifications.domain.notification_channel import NotificationChannel
        ch = NotificationChannel(organization_id=uuid4(), channel_type="EMAIL", enabled=True)
        repo.get_channel_by_id = AsyncMock(return_value=ch)
        repo.delete_channel = AsyncMock()
        await service.delete_channel(ch.id)
        repo.delete_channel.assert_awaited_once()

    async def test_subscribe_valid_event_returns_dict(self, svc):
        """Branch: valid event → subscription created"""
        service, repo = svc
        from features.notifications.domain.notification_subscription import NotificationSubscription
        sub = NotificationSubscription(user_id=uuid4(), event_type="RELEASE_VALIDATED", enabled=True)
        repo.upsert_subscription = AsyncMock(return_value=sub)
        result = await service.subscribe(uuid4(), "RELEASE_VALIDATED")
        assert result["event_type"] == "RELEASE_VALIDATED"

    async def test_update_user_preferences_none_values_skipped(self, svc):
        """Branch: None values → upsert not called for that event"""
        service, repo = svc
        repo.upsert_subscription = AsyncMock()
        repo.list_subscriptions = AsyncMock(return_value=[])
        await service.update_user_preferences(uuid4(), release_validated=True, weekly_digest=None)
        assert repo.upsert_subscription.await_count == 1

# ── ManageApiKeysUseCase ──────────────────────────────────────────────────────

class TestManageApiKeys:
    @pytest.fixture
    def svc(self):
        from features.identity.application.use_cases.manage_api_keys import ManageApiKeysUseCase
        repo = AsyncMock()
        return ManageApiKeysUseCase(repo, audit_logger=get_audit_logger(), api_key_pepper=settings.api_key_pepper), repo

    async def test_validate_key_valid_updates_last_used(self, svc):
        """Branch: active, not expired → update last_used_at"""
        service, repo = svc
        k = MagicMock(is_active=True)
        k.expires_at = None
        repo.get_by_hash = AsyncMock(return_value=k)
        repo.update = AsyncMock(return_value=k)
        result = await service.validate_api_key("svk_test-key")
        assert result is not None
        repo.update.assert_awaited_once()


# ── ConnectorService ──────────────────────────────────────────────────────────

class TestConnectorService:
    @pytest.fixture(autouse=True)
    def patch_settings_key(self, monkeypatch):
        from shared.infrastructure import config as cfg
        monkeypatch.setattr(cfg.settings, "encryption_key", _VALID_FERNET_KEY)

    @pytest.fixture
    def svc(self, credential_encryptor):
        from features.connectors.application.use_cases.connector_service import ConnectorService
        conn_repo = AsyncMock()
        registry = MagicMock()
        return ConnectorService(conn_repo, registry, credential_encryptor=credential_encryptor, audit_logger=get_audit_logger(), artifact_probe=HttpConnectorArtifactProbe()), conn_repo, registry

    async def test_register_success(self, svc):
        """Branch: no duplicate → connector created"""
        service, conn_repo, _ = svc
        conn_repo.list_by_organization = AsyncMock(return_value=[])
        saved = MagicMock()
        conn_repo.save = AsyncMock(return_value=saved)
        result = await service.register_connector(
            uuid4(), "TASK", "JIRA", "My Jira", {"token": "x"}, uuid4()
        )
        assert result == saved

    async def test_update_connector_name_only(self, svc):
        """Branch: only name provided → name updated, no re-encrypt"""
        service, conn_repo, _ = svc
        connector = MagicMock()
        connector.organization_id = uuid4()
        conn_repo.get_by_id = AsyncMock(return_value=connector)
        conn_repo.update = AsyncMock(return_value=connector)
        await service.update_connector(uuid4(), name="New Name")
        assert connector.name == "New Name"

    async def test_delete_connector_success(self, svc):
        """Branch: connector found → delete called"""
        service, conn_repo, _ = svc
        conn = MagicMock()
        conn.organization_id = uuid4()
        conn.name = "x"
        conn_repo.get_by_id = AsyncMock(return_value=conn)
        conn_repo.delete = AsyncMock()
        await service.delete_connector(uuid4(), uuid4())
        conn_repo.delete.assert_awaited_once()

    async def test_toggle_connector_updates_status(self, svc):
        """Branch: connector found → status updated"""
        service, conn_repo, _ = svc
        conn = MagicMock()
        updated = MagicMock()
        conn_repo.get_by_id = AsyncMock(return_value=conn)
        conn_repo.update = AsyncMock(return_value=updated)
        from shared.domain.enums import ConnectorStatus
        result = await service.toggle_connector_status(uuid4(), ConnectorStatus.INACTIVO, uuid4())
        assert conn.status == ConnectorStatus.INACTIVO


# ── TemplateService ───────────────────────────────────────────────────────────

class TestTemplateService:
    @pytest.fixture
    def svc(self):
        from features.verification.application.use_cases.template_service import TemplateService
        tmpl_repo = AsyncMock()
        prof_repo = AsyncMock()
        return TemplateService(tmpl_repo, prof_repo, audit_logger=get_audit_logger()), tmpl_repo, prof_repo

    async def test_create_success(self, svc):
        """Branch: no duplicate, profile exists → template created"""
        service, tmpl_repo, prof_repo = svc
        tmpl_repo.list_by_organization = AsyncMock(return_value=[])
        prof_repo.get_by_id = AsyncMock(return_value=MagicMock())
        from features.verification.domain.template import Template
        t = Template(organization_id=uuid4(), name="n", description="d", profile_id=uuid4(), created_by=uuid4())
        tmpl_repo.create = AsyncMock(return_value=t)
        result = await service.create_template("n", "d", uuid4(), uuid4(), uuid4())
        assert result.name == "n"

    async def test_update_partial_fields(self, svc):
        """Branch: name, description, is_archived provided → all updated"""
        service, tmpl_repo, _ = svc
        from features.verification.domain.template import Template
        t = Template(organization_id=uuid4(), name="old", description="old", profile_id=uuid4(), created_by=uuid4())
        tmpl_repo.get_by_id = AsyncMock(return_value=t)
        tmpl_repo.update = AsyncMock(return_value=t)
        await service.update_template(t.id, name="new", description="new", is_archived=True)
        assert t.name == "new"
        assert t.is_archived is True

    async def test_archive_success(self, svc):
        """Branch: template found → is_archived=True"""
        service, tmpl_repo, _ = svc
        from features.verification.domain.template import Template
        t = Template(organization_id=uuid4(), name="n", description="d", profile_id=uuid4(), created_by=uuid4())
        tmpl_repo.get_by_id = AsyncMock(return_value=t)
        tmpl_repo.update = AsyncMock(return_value=t)
        await service.archive_template(t.id)
        assert t.is_archived is True

    async def test_clone_success(self, svc):
        """Branch: valid clone → new template created"""
        service, tmpl_repo, _ = svc
        from features.verification.domain.template import Template
        original = Template(organization_id=uuid4(), name="n", description="d", profile_id=uuid4(), created_by=uuid4())
        cloned = Template(organization_id=uuid4(), name="new", description="d", profile_id=uuid4(), created_by=uuid4())
        tmpl_repo.get_by_id = AsyncMock(return_value=original)
        tmpl_repo.list_by_organization = AsyncMock(return_value=[])
        tmpl_repo.create = AsyncMock(return_value=cloned)
        result = await service.clone_template(original.id, "new", uuid4(), uuid4())
        assert result.name == "new"


# ── GetDashboardMetricsUseCase ────────────────────────────────────────────────

class TestDashboardMetrics:
    @pytest.fixture
    def svc(self):
        from features.reporting.application.use_cases.get_dashboard_metrics import GetDashboardMetricsUseCase
        rel_repo = AsyncMock()
        ver_repo = AsyncMock()
        return GetDashboardMetricsUseCase(rel_repo, ver_repo), rel_repo, ver_repo

    async def test_pass_rate_calculated_correctly(self, svc):
        """Branch: mixed verdicts → pass_rate < 100"""
        service, rel_repo, ver_repo = svc
        from shared.domain.enums import ReleaseStatus, VerdictType
        rel = _make_release(status=ReleaseStatus.VALIDA)
        rel_repo.list_by_organization = AsyncMock(return_value=[rel])
        from datetime import datetime
        valid_r = MagicMock(verdict=VerdictType.VALID, executed_at=datetime(2024, 1, 15))
        invalid_r = MagicMock(verdict=VerdictType.INVALID, executed_at=datetime(2024, 1, 15))
        ver_repo.find_by_release = AsyncMock(return_value=[valid_r, invalid_r])
        result = await service.execute(uuid4())
        assert result.pass_rate == 50.0


# ── RulesService ──────────────────────────────────────────────────────────────

class TestRulesService:
    @pytest.fixture
    def svc(self):
        from features.admin.application.use_cases.rules_service import RulesService
        repo = AsyncMock()
        return RulesService(repo), repo

    async def test_reload_rules_exception_returns_failure(self, svc):
        """Branch: list_all raises → success=False"""
        service, repo = svc
        repo.list_all = AsyncMock(side_effect=Exception("DB error"))
        result = await service.reload_custom_rules()
        assert result["success"] is False
        assert "error" in result["message"].lower() or "Error" in result["message"]


# ── ManageProfileUseCase ──────────────────────────────────────────────────────

class TestManageProfile:
    @pytest.fixture
    def svc(self):
        from features.verification.application.use_cases.manage_profile import ManageProfileUseCase
        profile_repo = AsyncMock()
        rule_repo = AsyncMock()
        return ManageProfileUseCase(profile_repo, rule_repo), profile_repo, rule_repo

    async def test_update_profile_set_default_unsets_existing(self, svc):
        """Branch: is_default=True, current not default → unset existing"""
        service, profile_repo, _ = svc
        from features.verification.domain.verification_profile import VerificationProfile
        p = VerificationProfile(id=uuid4(), organization_id=uuid4(), name="p", is_default=False)
        existing_default = VerificationProfile(id=uuid4(), organization_id=uuid4(), name="old", is_default=True)
        profile_repo.get_by_id = AsyncMock(return_value=p)
        profile_repo.get_default_for_organization = AsyncMock(return_value=existing_default)
        profile_repo.update = AsyncMock(return_value=p)
        await service.update_profile(p.id, is_default=True)
        assert existing_default.is_default is False

    async def test_delete_profile_success(self, svc):
        """Branch: profile found → delete called"""
        service, profile_repo, _ = svc
        from features.verification.domain.verification_profile import VerificationProfile
        p = VerificationProfile(id=uuid4(), organization_id=uuid4(), name="p")
        profile_repo.get_by_id = AsyncMock(return_value=p)
        profile_repo.delete = AsyncMock()
        await service.delete_profile(p.id, uuid4())
        profile_repo.delete.assert_awaited_once()

    async def test_add_rule_success(self, svc):
        """Branch: profile found → rule created"""
        service, profile_repo, rule_repo = svc
        from features.verification.domain.verification_profile import VerificationProfile
        from features.verification.domain.verification_rule import VerificationRule
        from shared.domain.enums import SeverityType
        p = VerificationProfile(id=uuid4(), organization_id=uuid4(), name="p")
        rule = VerificationRule(profile_id=p.id, rule_template="RV01", severity=SeverityType.HIGH)
        profile_repo.get_by_id = AsyncMock(return_value=p)
        rule_repo.create = AsyncMock(return_value=rule)
        result = await service.add_rule(p.id, "RV01")
        assert result.rule_template == "RV01"

    async def test_update_rule_all_fields(self, svc):
        """Branch: all optional fields provided → all updated"""
        service, _, rule_repo = svc
        from features.verification.domain.verification_rule import VerificationRule
        from shared.domain.enums import SeverityType
        rule = VerificationRule(profile_id=uuid4(), rule_template="RV01", severity=SeverityType.HIGH)
        rule_repo.get_by_id = AsyncMock(return_value=rule)
        rule_repo.update = AsyncMock(return_value=rule)
        conn_id = uuid4()
        await service.update_rule(
            rule.id,
            severity=SeverityType.LOW,
            connector_instance_id=conn_id,
            params={"k": "v"},
            display_order=5,
            is_active=False,
        )
        assert rule.severity == SeverityType.LOW
        assert rule.display_order == 5
        assert rule.is_active is False

    async def test_reorder_rules_success(self, svc):
        """Branch: profile found, rules match → display_order updated"""
        service, profile_repo, rule_repo = svc
        from features.verification.domain.verification_profile import VerificationProfile
        from features.verification.domain.verification_rule import VerificationRule
        from shared.domain.enums import SeverityType
        p = VerificationProfile(id=uuid4(), organization_id=uuid4(), name="p")
        rule_id = uuid4()
        rule = VerificationRule(profile_id=p.id, rule_template="RV01", severity=SeverityType.HIGH)
        profile_repo.get_by_id = AsyncMock(return_value=p)
        rule_repo.get_by_id = AsyncMock(return_value=rule)
        rule_repo.update = AsyncMock(return_value=rule)
        result = await service.reorder_rules(p.id, [rule_id])
        assert result[0].display_order == 0


# ── AuditLogger ───────────────────────────────────────────────────────────────

# ── EmailService ──────────────────────────────────────────────────────────────

class TestEmailService:
    def test_send_smtp_with_auth(self):
        """Branch: smtp_user and smtp_password set → starttls + login"""
        from shared.infrastructure.smtp_mailer import _send_smtp
        from shared.infrastructure import smtp_mailer as email_mod
        with patch.object(email_mod.settings, "smtp_user", "user"), \
             patch.object(email_mod.settings, "smtp_password", "pass"), \
             patch("smtplib.SMTP") as mock_smtp_cls:
            mock_ctx = MagicMock()
            mock_smtp_cls.return_value.__enter__ = MagicMock(return_value=mock_ctx)
            mock_smtp_cls.return_value.__exit__ = MagicMock(return_value=False)
            _send_smtp("to@x.com", "sub", "<html/>", "plain")
            mock_ctx.starttls.assert_called_once()
            mock_ctx.login.assert_called_once()


# ── Logger ────────────────────────────────────────────────────────────────────

class TestLogger:
    def test_configure_root_logger_adds_handler_when_none(self):
        """Branch: root has no handlers → handler added"""
        from shared.infrastructure.logger import _configure_root_logger
        root = logging.getLogger()
        original_handlers = root.handlers[:]
        root.handlers.clear()
        _configure_root_logger()
        assert len(root.handlers) >= 1
        root.handlers = original_handlers

# ── CustomRoleService ─────────────────────────────────────────────────────────

class TestCustomRoleService:
    @pytest.fixture
    def svc(self):
        from features.identity.application.use_cases.custom_role_service import CustomRoleService
        repo = AsyncMock()
        return CustomRoleService(repo, audit_logger=get_audit_logger()), repo

    async def test_create_success(self, svc):
        """Branch: no duplicate, has permissions → role created"""
        service, repo = svc
        from shared.domain.enums import Permission
        from features.identity.domain.custom_role import CustomRole
        role = CustomRole(id=uuid4(), organization_id=uuid4(), name="NewRole", permissions=[Permission.VIEW_DASHBOARD])
        repo.list_by_organization = AsyncMock(return_value=[])
        repo.create = AsyncMock(return_value=role)
        result = await service.create_role(uuid4(), "NewRole", [Permission.VIEW_DASHBOARD], uuid4())
        assert result.name == "NewRole"

    async def test_update_all_fields(self, svc):
        """Branch: name, permissions, is_active all provided → all updated"""
        service, repo = svc
        from shared.domain.enums import Permission
        role = MagicMock()
        role.name = "old"
        role.is_active = True
        repo.get_by_id = AsyncMock(return_value=role)
        repo.update = AsyncMock(return_value=role)
        await service.update_role(uuid4(), name="new", permissions=[Permission.VIEW_DASHBOARD], is_active=False)
        assert role.name == "new"
        assert role.is_active is False

# ── VerificationService ───────────────────────────────────────────────────────

class TestVerificationService:
    @pytest.fixture
    def svc(self, credential_encryptor):
        from features.verification.application.use_cases.verification_service import VerificationService
        rel_repo = AsyncMock()
        ver_repo = AsyncMock()
        task_queue = AsyncMock()
        registry = MagicMock()
        return VerificationService(rel_repo, ver_repo, task_queue, registry, credential_encryptor=credential_encryptor, audit_logger=get_audit_logger()), rel_repo, ver_repo, task_queue, registry

    async def test_launch_success_returns_task_id(self, svc):
        """Branch: valid release with artifacts → task enqueued"""
        service, rel_repo, _, task_queue, _ = svc
        from shared.domain.enums import ReleaseStatus
        release = MagicMock()
        release.status = ReleaseStatus.BORRADOR
        release.artifacts = [MagicMock()]
        rel_repo.get_by_id = AsyncMock(return_value=release)
        rel_repo.update_status = AsyncMock()
        task_queue.enqueue_verification_task = AsyncMock(return_value="task-123")
        result = await service.launch_verification(uuid4(), uuid4())
        assert result == "task-123"

    async def test_fetch_artifacts_connector_exception_silent(self, svc):
        """Branch: connector raises → exception silently caught"""
        service, rel_repo, _, _, registry = svc
        release = MagicMock()
        artifact = MagicMock()
        artifact.connector_implementation = "JIRA"
        release.artifacts = [artifact]
        rel_repo.get_by_id = AsyncMock(return_value=release)
        conn_impl = AsyncMock()
        conn_impl.fetch_artifact = AsyncMock(side_effect=Exception("conn error"))
        registry.get_by_implementation = MagicMock(return_value=conn_impl)
        result = await service.fetch_artifacts_via_connectors(uuid4())
        assert result == []

    async def test_get_verification_result_wrong_release(self, svc):
        """Branch: result belongs to different release → ValidationError"""
        service, rel_repo, ver_repo, *_ = svc
        release_id = uuid4()
        release = MagicMock()
        rel_repo.get_by_id = AsyncMock(return_value=release)
        result = MagicMock()
        result.release_id = uuid4()  # different
        ver_repo.find_by_id = AsyncMock(return_value=result)
        from shared.domain.exceptions import ValidationError
        uid_103 = uuid4()
        with pytest.raises(ValidationError, match="pertenece"):
            await service.get_verification_result(release_id, uid_103)

# ── ArtifactService ───────────────────────────────────────────────────────────

class TestArtifactService:
    @pytest.fixture
    def svc(self):
        from features.projects_releases.application.use_cases.artifact_service import ArtifactService
        art_repo = AsyncMock()
        rel_repo = AsyncMock()
        conn_repo = AsyncMock()
        return ArtifactService(art_repo, rel_repo, conn_repo, create_registered_connector_registry()), art_repo, rel_repo, conn_repo

    async def test_add_success(self, svc):
        """Branch: release found → artifact saved"""
        service, art_repo, rel_repo, conn_repo = svc
        from shared.domain.enums import ArtifactType
        org_id = uuid4()
        release = MagicMock()
        release.organization_id = org_id
        rel_repo.get_by_id = AsyncMock(return_value=release)
        connector = MagicMock()
        connector.connector_type = "GESTOR_TAREAS"
        connector.connector_implementation = "JIRA"
        connector.organization_id = org_id
        conn_repo.get_by_id = AsyncMock(return_value=connector)
        artifact = MagicMock()
        art_repo.save = AsyncMock(return_value=artifact)
        result = await service.add_artifact(uuid4(), uuid4(), "JIRA", ArtifactType.TAREA, "J-1")
        assert result == artifact

    async def test_remove_artifact_wrong_release_raises(self, svc):
        """Branch: artifact belongs to different release → ValidationError"""
        service, art_repo, rel_repo, _ = svc
        release_id = uuid4()
        rel_repo.get_by_id = AsyncMock(return_value=MagicMock())
        artifact = MagicMock()
        artifact.release_id = uuid4()  # different
        art_repo.find_by_id = AsyncMock(return_value=artifact)
        from shared.domain.exceptions import ValidationError
        uid_114 = uuid4()
        with pytest.raises(ValidationError, match="no pertenece"):
            await service.remove_artifact(release_id, uid_114)

# ── ManageProfileGaps ─────────────────────────────────────────────────────────

# ── OrganizationServiceGaps ───────────────────────────────────────────────────

class TestOrganizationServiceGaps:
    @pytest.fixture
    def svc(self):
        from features.organizations.application.use_cases.organization_service import OrganizationService
        org_repo = AsyncMock()
        project_repo = AsyncMock()
        user_repo = AsyncMock()
        return OrganizationService(org_repo, project_repo, user_repo, audit_logger=get_audit_logger()), org_repo, project_repo, user_repo

    async def test_list_accessible_projects(self, svc):
        """Branch: U3 admin sees projects from all orgs aggregated"""
        service, org_repo, project_repo, user_repo = svc
        from features.organizations.domain.organization import Organization
        from features.projects_releases.domain.project import Project
        from shared.domain.enums import UserRole

        org1 = Organization(id=uuid4(), name="o1", slug="o1")
        org2 = Organization(id=uuid4(), name="o2", slug="o2")
        org_repo.list_all = AsyncMock(return_value=[org1, org2])

        p1 = Project(id=uuid4(), name="p1", organization_id=org1.id, description="d", profile_id=uuid4())
        p2 = Project(id=uuid4(), name="p2", organization_id=org2.id, description="d", profile_id=uuid4())
        project_repo.list_by_organization = AsyncMock(side_effect=[[p1], [p2]])

        user_repo.get_by_id = AsyncMock(return_value=_make_user(role=UserRole.U3))

        results = await service.list_accessible_projects(uuid4())
        assert len(results) == 2


# ── TaskServiceGap ────────────────────────────────────────────────────────────

# ── TemplateServiceGaps ───────────────────────────────────────────────────────

# ── ReleaseServiceGaps ────────────────────────────────────────────────────────

# ── UserServiceGaps ───────────────────────────────────────────────────────────

# ── ConnectorService.configure_webhook ─────────────────────────────────────

class TestConnectorServiceConfigureWebhook:
    @pytest.fixture(autouse=True)
    def patch_settings_key(self, monkeypatch):
        from shared.infrastructure import config as cfg
        monkeypatch.setattr(cfg.settings, "encryption_key", _VALID_FERNET_KEY)

    @pytest.fixture
    def svc(self, credential_encryptor):
        from features.connectors.application.use_cases.connector_service import ConnectorService
        conn_repo = AsyncMock()
        registry = MagicMock()
        return ConnectorService(conn_repo, registry, credential_encryptor=credential_encryptor, audit_logger=get_audit_logger(), artifact_probe=HttpConnectorArtifactProbe()), conn_repo, registry

    def _connector(self, **overrides):
        from features.connectors.domain.connector_instance import ConnectorInstance
        from shared.domain.enums import ConnectorStatus
        defaults: Dict[str, Any] = dict(
            id=uuid4(), organization_id=uuid4(), connector_type="REPO_CODIGO",
            connector_implementation="GITHUB", name="gh", encrypted_credentials=b"x",
            status=ConnectorStatus.ACTIVO, webhook_secret_encrypted=None, webhook_enabled=False,
        )
        defaults.update(overrides)
        return ConnectorInstance(**defaults)

    async def test_configure_webhook_first_enable_generates_secret(self, svc):
        service, conn_repo, _ = svc
        connector = self._connector()
        conn_repo.get_by_id = AsyncMock(return_value=connector)
        conn_repo.update = AsyncMock(side_effect=lambda c: c)

        updated, secret = await service.configure_webhook(connector.id, True, uuid4())

        assert updated.webhook_enabled is True
        assert secret is not None
        assert updated.webhook_secret_encrypted is not None

# ── HandleIncomingWebhookUseCase ────────────────────────────────────────────

class TestHandleIncomingWebhookUseCase:
    @pytest.fixture
    def uc(self):
        from features.connectors.application.use_cases.handle_incoming_webhook import HandleIncomingWebhookUseCase
        connector_repo = AsyncMock()
        project_repo = AsyncMock()
        organization_repo = AsyncMock()
        release_service = AsyncMock()
        verification_service = AsyncMock()
        use_case = HandleIncomingWebhookUseCase(
            connector_repository=connector_repo,
            project_repository=project_repo,
            organization_repository=organization_repo,
            release_service=release_service,
            verification_service=verification_service,
            credential_encryptor=FernetCredentialEncryptor(_VALID_FERNET_KEY),
        )
        return use_case, connector_repo, project_repo, organization_repo, release_service, verification_service

    def _connector(self, secret_plaintext: bytes = b"s3cr3t", **overrides):
        from features.connectors.domain.connector_instance import ConnectorInstance
        from shared.domain.enums import ConnectorStatus
        from cryptography.fernet import Fernet
        encrypted = Fernet(_VALID_FERNET_KEY.encode()).encrypt(secret_plaintext) if secret_plaintext else None
        defaults: Dict[str, Any] = dict(
            id=uuid4(), organization_id=uuid4(), connector_type="REPO_CODIGO",
            connector_implementation="GITHUB", name="gh", encrypted_credentials=b"x",
            status=ConnectorStatus.ACTIVO, webhook_secret_encrypted=encrypted, webhook_enabled=True,
        )
        defaults.update(overrides)
        return ConnectorInstance(**defaults)

    def _project(self, organization_id):
        from features.projects_releases.domain.project import Project
        return Project(organization_id=organization_id, name="Proj", description="", profile_id=uuid4())

    def _github_signature(self, secret: str, body: bytes) -> str:
        import hashlib, hmac
        return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()

    async def test_valid_tag_event_creates_release_and_launches_verification(self, uc):
        use_case, connector_repo, project_repo, organization_repo, release_service, verification_service = uc
        from features.organizations.domain.organization import Organization
        from features.projects_releases.domain.release import Release

        connector = self._connector()
        project = self._project(connector.organization_id)
        connector_repo.get_by_id = AsyncMock(return_value=connector)
        project_repo.get_by_id = AsyncMock(return_value=project)
        owner_id = uuid4()
        organization_repo.get_by_id = AsyncMock(
            return_value=Organization(name="Org", slug="org", owner_id=owner_id, id=connector.organization_id)
        )
        release = Release(
            name="Proj v1.0.0", project_id=project.id, profile_id=project.profile_id,
            version="1.0.0", created_by=owner_id,
        )
        release_service.create_release = AsyncMock(return_value=release)
        release_service.add_artifact = AsyncMock()
        verification_service.launch_verification = AsyncMock(return_value="task-id")

        body = b'{"ref_type":"tag","ref":"v1.0.0"}'
        headers = {"X-Hub-Signature-256": self._github_signature("s3cr3t", body), "X-GitHub-Event": "create"}

        result = await use_case.handle_source_control_event(uuid4(), connector.id, body, headers)

        assert result == release.id
        release_service.create_release.assert_awaited_once()
        _, kwargs = release_service.create_release.call_args
        assert kwargs["version"] == "1.0.0"
        assert kwargs["user_id"] == owner_id
        release_service.add_artifact.assert_awaited_once()
        verification_service.launch_verification.assert_awaited_once_with(release_id=release.id, requested_by=owner_id)

# ── ConnectorServiceRemaining ─────────────────────────────────────────────────

# ── ReleaseServiceRemaining ───────────────────────────────────────────────────

# ── VerificationServiceRemaining ─────────────────────────────────────────────

# ── ConnectorServiceTestConnection ───────────────────────────────────────────

class TestConnectorServiceTestConnection:
    @pytest.fixture
    def svc(self, credential_encryptor):
        from features.connectors.application.use_cases.connector_service import ConnectorService
        connector_repo = AsyncMock()
        connector_registry = MagicMock()
        return ConnectorService(connector_repo, connector_registry, credential_encryptor=credential_encryptor, audit_logger=get_audit_logger(), artifact_probe=HttpConnectorArtifactProbe()), connector_repo, connector_registry

    async def test_test_connection_failure(self, svc):
        """Branch: test_connector_connection exception sets ERROR and raises"""
        service, connector_repo, connector_registry = svc
        from features.connectors.domain.connector_instance import ConnectorInstance
        from shared.domain.enums import ConnectorStatus
        c = ConnectorInstance(
            id=uuid4(), name="c1", connector_type="GESTOR_TAREAS",
            connector_implementation="JIRA", organization_id=uuid4(),
            encrypted_credentials=b"enc", status=ConnectorStatus.ACTIVO,
        )
        connector_repo.get_by_id = AsyncMock(return_value=c)
        connector_repo.update = AsyncMock()

        mock_impl = MagicMock()
        mock_impl.test_connection = MagicMock(side_effect=Exception("Boom"))
        connector_registry.get_by_implementation = MagicMock(return_value=mock_impl)

        with patch.object(service._credential_encryptor, "decrypt", return_value="{'key': 'val'}"):
            from shared.domain.exceptions import ConnectorConnectionFailedError
            uid_116 = uuid4()
            with pytest.raises(ConnectorConnectionFailedError):
                await service.test_connector_connection(c.id, uid_116)

        assert c.status == ConnectorStatus.ERROR
        connector_repo.update.assert_awaited_once()


class TestConnectorServiceBrowse:
    @pytest.fixture
    def svc(self, credential_encryptor):
        from features.connectors.application.use_cases.connector_service import ConnectorService
        connector_repo = AsyncMock()
        connector_registry = MagicMock()
        return ConnectorService(connector_repo, connector_registry, credential_encryptor=credential_encryptor, audit_logger=get_audit_logger(), artifact_probe=HttpConnectorArtifactProbe()), connector_repo, connector_registry

    async def test_browse_maps_items_generically_for_clickup(self, svc):
        """The browse mapping is generic per implementation (not Confluence-only):
        CLICKUP raw task items must come back as {ref, title, subtitle}."""
        service, connector_repo, connector_registry = svc
        from features.connectors.domain.connector_instance import ConnectorInstance
        from shared.domain.enums import ConnectorStatus
        c = ConnectorInstance(
            id=uuid4(), name="c1", connector_type="GESTOR_TAREAS",
            connector_implementation="CLICKUP", organization_id=uuid4(),
            encrypted_credentials=b"enc", status=ConnectorStatus.ACTIVO,
        )
        connector_repo.get_by_id = AsyncMock(return_value=c)

        mock_impl = MagicMock()
        mock_impl.list_artifacts = AsyncMock(return_value=[
            {"id": "868czmkt6", "name": "Release 1.0.0", "status": {"status": "in progress"}},
        ])
        connector_registry.get_by_implementation = MagicMock(return_value=mock_impl)

        with patch.object(service._credential_encryptor, "decrypt", return_value="{'token': 'tok', 'team_id': '1'}"):
            items = await service.browse_connector_items(c.id, query="Release")

        assert items == [{"ref": "868czmkt6", "title": "Release 1.0.0", "subtitle": "in progress"}]

    async def test_browse_jira_query_by_issue_key_adds_key_clause(self, svc):
        """Regression guard: searching 'SVAES-1' must match by issue key, not only
        by free-text content - otherwise issues are only found if their key happens
        to appear in the summary/description text."""
        service, connector_repo, connector_registry = svc
        from features.connectors.domain.connector_instance import ConnectorInstance
        from shared.domain.enums import ConnectorStatus
        c = ConnectorInstance(
            id=uuid4(), name="c1", connector_type="GESTOR_TAREAS",
            connector_implementation="JIRA", organization_id=uuid4(),
            encrypted_credentials=b"enc", status=ConnectorStatus.ACTIVO,
        )
        connector_repo.get_by_id = AsyncMock(return_value=c)

        mock_impl = MagicMock()
        mock_impl.list_artifacts = AsyncMock(return_value=[])
        connector_registry.get_by_implementation = MagicMock(return_value=mock_impl)

        with patch.object(service._credential_encryptor, "decrypt", return_value="{'token': 'tok'}"):
            await service.browse_connector_items(c.id, query="SVAES-1")

        jql = mock_impl.list_artifacts.call_args[0][0]["jql"]
        assert 'key = "SVAES-1"' in jql

# ── UserServiceMoreGaps ───────────────────────────────────────────────────────

class TestUserServiceMoreGaps:
    @pytest.fixture
    def svc(self):
        from features.identity.application.use_cases.user_service import UserService
        user_repo = AsyncMock()
        org_repo = AsyncMock()
        from features.identity.infrastructure.gateways.password_hasher import BcryptPasswordHasher
        password_hasher = BcryptPasswordHasher()
        return UserService(user_repo, org_repo, password_hasher, audit_logger=get_audit_logger()), user_repo, org_repo, password_hasher

    async def test_update_global_role_success(self, svc):
        """Branch: update_global_role found updates role"""
        service, user_repo, _, _ = svc
        from features.identity.domain.user import User
        from shared.domain.enums import UserRole
        u = User(id=uuid4(), email="t@t.com", hashed_password="h", display_name="T", role=UserRole.U2)
        user_repo.get_by_id = AsyncMock(return_value=u)
        user_repo.update = AsyncMock(return_value=u)
        result = await service.update_global_role(u.id, UserRole.U3, uuid4())
        assert result.role == UserRole.U3


# ── AuthServiceGap ────────────────────────────────────────────────────────────

# ── TemplateServiceList ───────────────────────────────────────────────────────

# ── ReleaseServiceFinal ───────────────────────────────────────────────────────

class TestReleaseServiceFinal:
    @pytest.fixture
    def svc(self):
        from features.projects_releases.application.use_cases.release_service import CreateReleaseUseCase
        release_repo = AsyncMock()
        project_repo = AsyncMock()
        profile_repo = AsyncMock()
        return CreateReleaseUseCase(release_repo, project_repo, profile_repo, audit_logger=get_audit_logger()), release_repo

    async def test_remove_artifact(self, svc):
        """Branch: remove_artifact removes artifact from release and deletes"""
        service, release_repo = svc
        from features.projects_releases.domain.release import Release
        from features.projects_releases.domain.artifact import Artifact

        art_id = uuid4()
        artifact = Artifact(
            id=art_id, release_id=uuid4(), connector_instance_id=uuid4(),
            connector_implementation="JIRA", artifact_type="TAREA",
            external_ref="REF-1",
        )
        r = Release(
            id=artifact.release_id, name="r1", version="1.0", project_id=uuid4(),
            profile_id=uuid4(), created_by=uuid4(), artifacts=[artifact],
        )
        release_repo.get_artifact_by_id = AsyncMock(return_value=artifact)
        release_repo.get_by_id = AsyncMock(return_value=r)
        release_repo.update = AsyncMock()
        release_repo.delete_artifact = AsyncMock()

        await service.remove_artifact(art_id)
        release_repo.delete_artifact.assert_awaited_once()

# ── ManageApiKeysGap ──────────────────────────────────────────────────────────

# ── ProfileServiceWrappers ────────────────────────────────────────────────────

class TestProfileServiceWrappers:
    @pytest.fixture
    def svc(self):
        from features.verification.application.use_cases.profile_service import ProfileService
        profile_repo = AsyncMock()
        rule_repo = AsyncMock()
        return ProfileService(profile_repo, rule_repo, audit_logger=get_audit_logger(), schedule_is_valid=croniter.is_valid), profile_repo, rule_repo

    @pytest.fixture(autouse=True)
    def _patch_audit(self, svc):
        service, _, _ = svc
        with patch.object(service._audit_logger, "log"):
            yield

    async def test_create_profile_default_unsets_existing(self, svc):
        """Branch: ProfileService.create_profile is_default=True, existing default → unset"""
        service, profile_repo, rule_repo = svc
        from features.verification.domain.verification_profile import VerificationProfile
        existing = VerificationProfile(id=uuid4(), organization_id=uuid4(), name="old", is_default=True)
        new_p = VerificationProfile(id=uuid4(), organization_id=uuid4(), name="new", is_default=True)
        profile_repo.get_default_for_organization = AsyncMock(return_value=existing)
        profile_repo.update = AsyncMock(return_value=existing)
        profile_repo.create = AsyncMock(return_value=new_p)

        result = await service.create_profile(uuid4(), "new", is_default=True)
        assert existing.is_default is False
        assert result == new_p

    async def test_update_profile_success(self, svc):
        """Branch: ProfileService.update_profile → delegates + audits"""
        service, profile_repo, rule_repo = svc
        from features.verification.domain.verification_profile import VerificationProfile
        p = VerificationProfile(id=uuid4(), organization_id=uuid4(), name="updated-name")
        profile_repo.get_by_id = AsyncMock(return_value=p)
        profile_repo.update = AsyncMock(return_value=p)

        result = await service.update_profile(p.id, name="updated-name")
        assert result.name == "updated-name"

    async def test_duplicate_profile_success(self, svc):
        """Branch: ProfileService.duplicate_profile → delegates"""
        service, profile_repo, rule_repo = svc
        from features.verification.domain.verification_profile import VerificationProfile
        from features.verification.domain.verification_rule import VerificationRule
        from shared.domain.enums import SeverityType

        rule = VerificationRule(profile_id=uuid4(), rule_template="RV01", severity=SeverityType.HIGH)
        original = VerificationProfile(id=uuid4(), organization_id=uuid4(), name="orig", rules=[rule])
        copy = VerificationProfile(id=uuid4(), organization_id=uuid4(), name="copy")
        profile_repo.get_by_id = AsyncMock(side_effect=[original, copy])
        profile_repo.create = AsyncMock(return_value=copy)
        rule_repo.create = AsyncMock(return_value=rule)

        result = await service.duplicate_profile(original.id, "copy")
        assert result.name == "copy"

    async def test_delete_profile_success(self, svc):
        """Branch: ProfileService.delete_profile found → deletes + audits"""
        service, profile_repo, rule_repo = svc
        from features.verification.domain.verification_profile import VerificationProfile
        p = VerificationProfile(id=uuid4(), organization_id=uuid4(), name="p")
        profile_repo.get_by_id = AsyncMock(return_value=p)
        profile_repo.delete = AsyncMock()

        await service.delete_profile(p.id, uuid4())
        profile_repo.delete.assert_awaited_once()

    async def test_add_rule_custom_field_check_valid_params_success(self, svc):
        """Branch: add_rule with rule_template=custom_field_check and valid params → creates"""
        service, profile_repo, rule_repo = svc
        from features.verification.domain.verification_profile import VerificationProfile
        from features.verification.domain.verification_rule import VerificationRule
        from shared.domain.enums import SeverityType

        p = VerificationProfile(id=uuid4(), organization_id=uuid4(), name="p")
        params = {"artifact_type": "TAREA", "field": "epic_id", "operator": "non_empty"}
        rule = VerificationRule(profile_id=p.id, rule_template="custom_field_check", severity=SeverityType.HIGH, params=params)
        profile_repo.get_by_id = AsyncMock(return_value=p)
        rule_repo.create = AsyncMock(return_value=rule)

        result = await service.add_rule(p.id, "custom_field_check", params=params)
        assert result.rule_template == "custom_field_check"

    async def test_update_rule_success(self, svc):
        """Branch: ProfileService.update_rule → delegates + audits"""
        service, profile_repo, rule_repo = svc
        from features.verification.domain.verification_rule import VerificationRule
        from features.verification.domain.verification_profile import VerificationProfile
        from shared.domain.enums import SeverityType

        rule = VerificationRule(profile_id=uuid4(), rule_template="RV01", severity=SeverityType.HIGH)
        profile = VerificationProfile(id=rule.profile_id, organization_id=uuid4(), name="test", is_default=False)
        rule_repo.get_by_id = AsyncMock(return_value=rule)
        rule_repo.update = AsyncMock(return_value=rule)
        profile_repo.get_by_id = AsyncMock(return_value=profile)

        result = await service.update_rule(rule.id, severity=SeverityType.LOW)
        assert result.severity == SeverityType.LOW

    async def test_delete_rule_success(self, svc):
        """Branch: ProfileService.delete_rule → delegates"""
        service, profile_repo, rule_repo = svc
        from features.verification.domain.verification_rule import VerificationRule
        from features.verification.domain.verification_profile import VerificationProfile
        from shared.domain.enums import SeverityType

        rule = VerificationRule(profile_id=uuid4(), rule_template="RV01", severity=SeverityType.HIGH)
        profile = VerificationProfile(id=rule.profile_id, organization_id=uuid4(), name="test", is_default=False)
        rule_repo.get_by_id = AsyncMock(return_value=rule)
        rule_repo.delete = AsyncMock()
        profile_repo.get_by_id = AsyncMock(return_value=profile)

        await service.delete_rule(rule.id, uuid4())
        rule_repo.delete.assert_awaited_once()


# ── Multi-organization support ────────────────────────────────────────────────
# A user can belong to more than one organization simultaneously, holding an
# independent role in each (e.g. ADMIN in org A and OPERATOR in org B). These
# tests exercise UserService/OrganizationService wired with a real
# IUserMembershipRepository mock, which is how bootstrap.dependencies wires them in
# production. When user_membership_repository is None (legacy fixtures above),
# behaviour falls back to the pre-multi-org single-organization semantics.

class TestUserServiceMultiOrg:
    @pytest.fixture
    def svc(self):
        from features.identity.application.use_cases.user_service import UserService
        user_repo = AsyncMock()
        org_repo = AsyncMock()
        pw_hasher = MagicMock()
        membership_repo = AsyncMock()
        service = UserService(user_repo, org_repo, pw_hasher, user_membership_repository=membership_repo, audit_logger=get_audit_logger())
        return service, user_repo, org_repo, pw_hasher, membership_repo

    async def test_invite_existing_active_user_to_second_org_adds_membership(self, svc):
        """An admin of org A can be invited into org B as OPERATOR without disturbing org A."""
        from features.organizations.domain.organization import Organization
        from shared.domain.enums import UserRole
        service, user_repo, org_repo, _, membership_repo = svc

        org_a = uuid4()
        org_b = uuid4()
        existing = _make_user(role=UserRole.U3, organization_id=org_a)
        existing.is_active = True
        existing.activation_token = None

        org_repo.get_by_id = AsyncMock(return_value=Organization(name="B", slug="b", id=org_b))
        user_repo.get_by_email = AsyncMock(return_value=existing)
        membership_repo.get = AsyncMock(return_value=None)
        membership_repo.create = AsyncMock()

        result = await service.invite_user(org_b, existing.email, UserRole.U2, uuid4())

        membership_repo.create.assert_awaited_once()
        created_membership = membership_repo.create.call_args.args[0]
        assert created_membership.organization_id == org_b
        assert created_membership.role == UserRole.U2
        # Active org (A) untouched: no user_repo.update call for the active-org fields.
        user_repo.update.assert_not_awaited()
        # Response reflects the role granted in the org just joined, not the active one.
        assert result.role == UserRole.U2

    async def test_invite_brand_new_user_creates_membership(self, svc):
        from features.organizations.domain.organization import Organization
        from shared.domain.enums import UserRole
        service, user_repo, org_repo, pw_hasher, membership_repo = svc

        org_id = uuid4()
        org_repo.get_by_id = AsyncMock(return_value=Organization(name="A", slug="a", id=org_id))
        user_repo.get_by_email = AsyncMock(return_value=None)
        pw_hasher.hash_password = MagicMock(return_value="hashed")
        created = _make_user(role=UserRole.U2, organization_id=org_id)
        user_repo.create = AsyncMock(return_value=created)
        membership_repo.create = AsyncMock()

        await service.invite_user(org_id, "new@test.com", UserRole.U2, uuid4())

        membership_repo.create.assert_awaited_once()
        assert membership_repo.create.call_args.args[0].user_id == created.id

    async def test_update_user_role_in_active_org_persists(self, svc):
        from features.organizations.domain.organization import Organization
        from features.identity.domain.user import UserMembership
        from shared.domain.enums import UserRole
        service, user_repo, org_repo, _, membership_repo = svc

        org_id = uuid4()
        user = _make_user(role=UserRole.U2, organization_id=org_id)
        user_repo.get_by_id = AsyncMock(return_value=user)
        membership_repo.get = AsyncMock(return_value=UserMembership(
            id=uuid4(), user_id=user.id, organization_id=org_id, role=UserRole.U2,
        ))
        org_repo.get_by_id = AsyncMock(return_value=Organization(name="A", slug="a", id=org_id, owner_id=uuid4()))
        membership_repo.update_role = AsyncMock()
        user_repo.update = AsyncMock(return_value=user)

        await service.update_user_role(user.id, org_id, UserRole.U4, uuid4())

        user_repo.update.assert_awaited_once()
        assert user.role == UserRole.U4

    async def test_remove_user_from_org_falls_back_to_remaining_membership(self, svc):
        """A user removed from their active org, who still belongs to another org,
        becomes active in that remaining org instead of losing all org context."""
        from features.organizations.domain.organization import Organization
        from features.identity.domain.user import UserMembership
        from shared.domain.enums import UserRole
        service, user_repo, org_repo, _, membership_repo = svc

        active_org = uuid4()
        remaining_org = uuid4()
        user = _make_user(role=UserRole.U2, organization_id=active_org)
        user_repo.get_by_id = AsyncMock(return_value=user)
        membership_repo.get = AsyncMock(return_value=UserMembership(
            id=uuid4(), user_id=user.id, organization_id=active_org, role=UserRole.U2,
        ))
        org_repo.get_by_id = AsyncMock(return_value=Organization(name="A", slug="a", id=active_org, owner_id=uuid4()))
        membership_repo.delete = AsyncMock()
        membership_repo.list_by_user = AsyncMock(return_value=[
            UserMembership(id=uuid4(), user_id=user.id, organization_id=remaining_org, role=UserRole.U4),
        ])
        user_repo.update = AsyncMock(return_value=user)

        await service.remove_user_from_organization(user.id, active_org, uuid4())

        membership_repo.delete.assert_awaited_once_with(user.id, active_org)
        assert user.organization_id == remaining_org
        assert user.role == UserRole.U4

    async def test_list_organization_users_reflects_per_org_role(self, svc):
        """A user who is ADMIN in their active org but OPERATOR in this org must be
        listed with the OPERATOR role here, not their globally-active role."""
        from features.identity.domain.user import UserMembership
        from shared.domain.enums import UserRole
        service, user_repo, org_repo, _, membership_repo = svc

        org_id = uuid4()
        member = _make_user(role=UserRole.U3, organization_id=uuid4())  # active elsewhere as ADMIN
        membership_repo.list_by_organization = AsyncMock(return_value=[
            UserMembership(id=uuid4(), user_id=member.id, organization_id=org_id, role=UserRole.U2),
        ])
        user_repo.get_by_id = AsyncMock(return_value=member)

        users = await service.list_organization_users(org_id)

        assert len(users) == 1
        assert users[0].role == UserRole.U2

    async def test_switch_active_organization_success(self, svc):
        from features.identity.domain.user import UserMembership
        from shared.domain.enums import UserRole
        service, user_repo, _, _, membership_repo = svc

        target_org = uuid4()
        user = _make_user(role=UserRole.U2, organization_id=uuid4())
        user_repo.get_by_id = AsyncMock(return_value=user)
        membership_repo.get = AsyncMock(return_value=UserMembership(
            id=uuid4(), user_id=user.id, organization_id=target_org, role=UserRole.U4,
        ))
        user_repo.update = AsyncMock(return_value=user)

        result = await service.switch_active_organization(user.id, target_org)

        assert result.organization_id == target_org
        assert result.role == UserRole.U4

    async def test_delete_user_account_checks_all_memberships_not_just_active(self, svc):
        """Ownership checks on account deletion must cover every org the user belongs
        to, not only their currently-active one."""
        from features.organizations.domain.organization import Organization
        from features.identity.domain.user import UserMembership
        from shared.domain.enums import UserRole
        service, user_repo, org_repo, pw_hasher, membership_repo = svc

        owned_org = uuid4()
        user = _make_user(role=UserRole.U2, organization_id=uuid4())
        user_repo.get_by_id = AsyncMock(return_value=user)
        pw_hasher.verify_password = MagicMock(return_value=True)
        membership_repo.list_by_user = AsyncMock(return_value=[
            UserMembership(id=uuid4(), user_id=user.id, organization_id=owned_org, role=UserRole.U4),
        ])
        org_repo.get_by_id = AsyncMock(return_value=Organization(name="Owned", slug="owned", id=owned_org, owner_id=user.id))
        user_repo.list_all = AsyncMock(return_value=[user])  # sole member
        org_repo.delete = AsyncMock()
        membership_repo.delete_all_for_user = AsyncMock()
        user_repo.delete = AsyncMock()

        await service.delete_user_account(user.id, user.id, "pw")

        org_repo.delete.assert_awaited_once_with(owned_org)
        membership_repo.delete_all_for_user.assert_awaited_once_with(user.id)


class TestOrganizationServiceMultiOrg:
    @pytest.fixture
    def svc(self):
        from features.organizations.application.use_cases.organization_service import OrganizationService
        org_repo = AsyncMock()
        project_repo = AsyncMock()
        user_repo = AsyncMock()
        membership_repo = AsyncMock()
        service = OrganizationService(
            organization_repository=org_repo,
            project_repository=project_repo,
            user_repository=user_repo,
            user_membership_repository=membership_repo,
            audit_logger=get_audit_logger(),
        )
        return service, org_repo, project_repo, user_repo, membership_repo

    async def test_transfer_ownership_updates_membership_roles(self, svc):
        """Old owner demoted to OPERATOR and new owner promoted to MANAGER in the
        membership table, mirroring the per-org role change."""
        from features.organizations.domain.organization import Organization
        from features.identity.domain.user import UserMembership
        from shared.domain.enums import UserRole
        service, org_repo, _, user_repo, membership_repo = svc

        org_id = uuid4()
        old_owner = _make_user(role=UserRole.U4, organization_id=org_id)
        new_owner = _make_user(role=UserRole.U2, organization_id=org_id)
        org = Organization(name="Acme", slug="acme", id=org_id, owner_id=old_owner.id)

        org_repo.get_by_id = AsyncMock(return_value=org)
        org_repo.update = AsyncMock(return_value=org)

        async def get_by_id(uid):
            return old_owner if uid == old_owner.id else new_owner
        user_repo.get_by_id = AsyncMock(side_effect=get_by_id)
        user_repo.update = AsyncMock()

        membership_repo.get = AsyncMock(side_effect=lambda uid, oid: UserMembership(
            id=uuid4(), user_id=uid, organization_id=oid, role=UserRole.U4 if uid == old_owner.id else UserRole.U2,
        ))
        membership_repo.update_role = AsyncMock()

        await service.transfer_ownership(org_id, new_owner.id, requested_by=old_owner.id)

        membership_repo.update_role.assert_any_call(old_owner.id, org_id, UserRole.U2)
        membership_repo.update_role.assert_any_call(new_owner.id, org_id, UserRole.U4)
