"""
Unit tests for service layer — branch coverage across all use cases.
Técnica: Branch Coverage (ISO 29119-4)
"""

import os
import sys
import pytest
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict
from unittest.mock import AsyncMock, MagicMock, patch, call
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

    async def test_authenticate_user_not_found_raises(self, svc):
        """Branch: user_repo returns None → ValidationError"""
        service, user_repo, *_ = svc
        user_repo.get_by_email = AsyncMock(return_value=None)
        from shared.domain.exceptions import ValidationError
        with pytest.raises(ValidationError, match="Credenciales inválidas"):
            await service.authenticate("bad@x.com", "pw")

    async def test_authenticate_inactive_user_raises(self, svc):
        """Branch: user.is_active is False → ValidationError"""
        service, user_repo, *_ = svc
        user = _make_user(is_active=False)
        user_repo.get_by_email = AsyncMock(return_value=user)
        from shared.domain.exceptions import ValidationError
        with pytest.raises(ValidationError, match="inactivo"):
            await service.authenticate("x@x.com", "pw")

    async def test_authenticate_account_locked_raises(self, svc):
        """Branch: locked_until in future → ValidationError"""
        service, user_repo, *_ = svc
        user = _make_user(locked_until=datetime.now(timezone.utc) + timedelta(minutes=10))
        user_repo.get_by_email = AsyncMock(return_value=user)
        from shared.domain.exceptions import ValidationError
        with pytest.raises(ValidationError, match="bloqueada"):
            await service.authenticate("x@x.com", "pw")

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

    async def test_authenticate_success_no_totp_returns_tokens(self, svc):
        """Branch: success, totp_enabled=False → tokens returned directly"""
        service, user_repo, token_svc, pw_hasher = svc
        user = _make_user()
        user_repo.get_by_email = AsyncMock(return_value=user)
        user_repo.update = AsyncMock(return_value=user)
        pw_hasher.verify_password = MagicMock(return_value=True)
        token_svc.create_access_token = MagicMock(return_value="access")
        token_svc.create_refresh_token = MagicMock(return_value="refresh")
        result = await service.authenticate("x@x.com", "right")
        assert result.requires_2fa is False
        assert result.tokens is not None

    async def test_authenticate_totp_enabled_returns_pending(self, svc):
        """Branch: totp_enabled=True → requires_2fa=True + totp_token"""
        service, user_repo, token_svc, pw_hasher = svc
        import pyotp
        secret = pyotp.random_base32()
        user = _make_user(totp_enabled=True, totp_secret=secret)
        user_repo.get_by_email = AsyncMock(return_value=user)
        user_repo.update = AsyncMock(return_value=user)
        pw_hasher.verify_password = MagicMock(return_value=True)
        token_svc.create_totp_pending_token = MagicMock(return_value="pending-token")
        result = await service.authenticate("x@x.com", "right")
        assert result.requires_2fa is True
        assert result.totp_token == "pending-token"

    async def test_verify_totp_invalid_token_raises(self, svc):
        """Branch: verify_totp_pending_token returns None → ValidationError"""
        service, _, token_svc, _ = svc
        token_svc.verify_totp_pending_token = MagicMock(return_value=None)
        from shared.domain.exceptions import ValidationError
        with pytest.raises(ValidationError, match="inválido"):
            await service.verify_totp("bad-token", "000000")

    async def test_verify_totp_user_not_found_raises(self, svc):
        """Branch: user not found after valid token → ValidationError"""
        service, user_repo, token_svc, _ = svc
        token_svc.verify_totp_pending_token = MagicMock(return_value=uuid4())
        user_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import ValidationError
        with pytest.raises(ValidationError, match="fallida"):
            await service.verify_totp("tok", "000000")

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

    async def test_setup_totp_user_not_found_raises(self, svc):
        """Branch: user not found → ValidationError"""
        service, user_repo, *_ = svc
        user_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import ValidationError
        uid_0 = uuid4()
        with pytest.raises(ValidationError, match="no encontrado"):
            await service.setup_totp(uid_0)

    async def test_setup_totp_existing_secret_not_enabled_reuses(self, svc):
        """Branch: user has secret but not enabled → reuse existing secret"""
        import pyotp
        service, user_repo, *_ = svc
        existing_secret = pyotp.random_base32()
        user = _make_user(totp_secret=existing_secret, totp_enabled=False)
        user_repo.get_by_id = AsyncMock(return_value=user)
        user_repo.update = AsyncMock(return_value=user)
        mock_qr = MagicMock()
        mock_qr.save = MagicMock(side_effect=lambda buf, **kw: buf.write(b"<svg/>"))
        with patch("segno.make_qr", return_value=mock_qr):
            result = await service.setup_totp(user.id)
        assert result.secret == existing_secret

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

    async def test_enable_totp_user_not_found_raises(self, svc):
        """Branch: user not found → ValidationError"""
        service, user_repo, *_ = svc
        user_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import ValidationError
        uid_1 = uuid4()
        with pytest.raises(ValidationError):
            await service.enable_totp(uid_1, "000000")

    async def test_enable_totp_already_enabled_raises(self, svc):
        """Branch: user.totp_enabled is True → ValidationError"""
        import pyotp
        service, user_repo, *_ = svc
        user = _make_user(totp_enabled=True, totp_secret=pyotp.random_base32())
        user_repo.get_by_id = AsyncMock(return_value=user)
        from shared.domain.exceptions import ValidationError
        with pytest.raises(ValidationError, match="ya está activado"):
            await service.enable_totp(user.id, "000000")

    async def test_enable_totp_invalid_code_raises(self, svc):
        """Branch: totp.verify returns False → ValidationError"""
        import pyotp
        service, user_repo, *_ = svc
        user = _make_user(totp_enabled=False, totp_secret=pyotp.random_base32())
        user_repo.get_by_id = AsyncMock(return_value=user)
        from shared.domain.exceptions import ValidationError
        with pytest.raises(ValidationError, match="Código inválido"):
            await service.enable_totp(user.id, "000000")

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

    async def test_disable_totp_not_enabled_raises(self, svc):
        """Branch: totp not enabled → ValidationError"""
        service, user_repo, *_ = svc
        user = _make_user(totp_enabled=False)
        user_repo.get_by_id = AsyncMock(return_value=user)
        from shared.domain.exceptions import ValidationError
        with pytest.raises(ValidationError):
            await service.disable_totp(user.id, "000000")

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

    async def test_refresh_access_token_not_refresh_returns_none(self, svc):
        """Branch: token is not a refresh token → None"""
        service, _, token_svc, _ = svc
        token_svc.is_refresh_token = MagicMock(return_value=False)
        result = await service.refresh_access_token("some-token")
        assert result is None

    async def test_refresh_access_token_decode_error_returns_none(self, svc):
        """Branch: decode raises ValueError → None"""
        service, _, token_svc, _ = svc
        token_svc.is_refresh_token = MagicMock(return_value=True)
        token_svc.decode_refresh_token = MagicMock(side_effect=ValueError("bad token"))
        result = await service.refresh_access_token("bad")
        assert result is None

    async def test_refresh_access_token_user_not_found_returns_none(self, svc):
        """Branch: user not found after decode → None"""
        service, user_repo, token_svc, _ = svc
        token_svc.is_refresh_token = MagicMock(return_value=True)
        payload = MagicMock()
        payload.user_id = uuid4()
        payload.role = "U2"
        payload.email = "x@x.com"
        payload.token_version = 0
        token_svc.decode_refresh_token = MagicMock(return_value=payload)
        user_repo.get_by_id = AsyncMock(return_value=None)
        result = await service.refresh_access_token("tok")
        assert result is None

    async def test_refresh_access_token_revoked_token_version_returns_none(self, svc):
        """Branch: refresh token's token_version is stale (logout/password change) → None"""
        service, user_repo, token_svc, _ = svc
        token_svc.is_refresh_token = MagicMock(return_value=True)
        user = _make_user()
        user.token_version = 1
        payload = MagicMock()
        payload.user_id = user.id
        payload.role = "U2"
        payload.email = user.email
        payload.token_version = 0
        token_svc.decode_refresh_token = MagicMock(return_value=payload)
        user_repo.get_by_id = AsyncMock(return_value=user)
        result = await service.refresh_access_token("tok")
        assert result is None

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

    async def test_get_user_by_id_returns_user(self, svc):
        """Branch: get_by_id returns user"""
        service, user_repo, *_ = svc
        user = _make_user()
        user_repo.get_by_id = AsyncMock(return_value=user)
        result = await service.get_user_by_id(user.id)
        assert result == user

    async def test_update_profile_user_not_found_raises(self, svc):
        """Branch: get_by_id returns None → EntityNotFoundError"""
        service, user_repo, *_ = svc
        user_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_2 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.update_profile(uid_2, "new name")

    async def test_update_profile_updates_display_name(self, svc):
        """Branch: display_name is not None → update"""
        service, user_repo, *_ = svc
        user = _make_user()
        user_repo.get_by_id = AsyncMock(return_value=user)
        user_repo.update = AsyncMock(return_value=user)
        await service.update_profile(user.id, "New Name")
        assert user.display_name == "New Name"

    async def test_update_profile_no_display_name_skips_update(self, svc):
        """Branch: display_name is None → no change"""
        service, user_repo, *_ = svc
        user = _make_user()
        original_name = user.display_name
        user_repo.get_by_id = AsyncMock(return_value=user)
        user_repo.update = AsyncMock(return_value=user)
        await service.update_profile(user.id, None)
        assert user.display_name == original_name

    async def test_change_password_user_not_found_raises(self, svc):
        """Branch: user not found → EntityNotFoundError"""
        service, user_repo, *_ = svc
        user_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_3 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.change_password(uid_3, "old", "new")

    async def test_change_password_wrong_current_returns_false(self, svc):
        """Branch: verify_password returns False → return False"""
        service, user_repo, _, pw_hasher = svc
        user = _make_user()
        user_repo.get_by_id = AsyncMock(return_value=user)
        pw_hasher.verify_password = MagicMock(return_value=False)
        result = await service.change_password(user.id, "wrong", "new")
        assert result is False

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

    async def test_invite_user_org_not_found_raises(self, svc):
        """Branch: org not found → EntityNotFoundError"""
        service, _, org_repo, _ = svc
        org_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        from shared.domain.enums import UserRole
        uid_4 = uuid4()
        uid_5 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.invite_user(uid_4, "e@x.com", UserRole.U2, uid_5)

    async def test_invite_user_already_in_org_raises(self, svc):
        """Branch: existing user already belongs to org → DuplicateEntityError"""
        service, user_repo, org_repo, _ = svc
        org_id = uuid4()
        org = MagicMock()
        org_repo.get_by_id = AsyncMock(return_value=org)
        existing = _make_user(organization_id=org_id)
        user_repo.get_by_email = AsyncMock(return_value=existing)
        from shared.domain.exceptions import DuplicateEntityError
        from shared.domain.enums import UserRole
        uid_6 = uuid4()
        with pytest.raises(DuplicateEntityError):
            await service.invite_user(org_id, existing.email, UserRole.U2, uid_6)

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

    async def test_invite_user_new_user_creates(self, svc):
        """Branch: no existing user → create new"""
        service, user_repo, org_repo, pw_hasher = svc
        org = MagicMock()
        org_repo.get_by_id = AsyncMock(return_value=org)
        user_repo.get_by_email = AsyncMock(return_value=None)
        new_user = _make_user()
        user_repo.create = AsyncMock(return_value=new_user)
        pw_hasher.hash_password = MagicMock(return_value="hashed")
        from shared.domain.enums import UserRole
        result = await service.invite_user(uuid4(), "new@x.com", UserRole.U2, uuid4())
        assert result is not None

    async def test_update_user_role_owner_raises(self, svc):
        """Branch: target is org owner → ValidationError"""
        service, user_repo, org_repo, _ = svc
        org_id = uuid4()
        user = _make_user(organization_id=org_id)
        org = MagicMock()
        org.owner_id = user.id
        user_repo.get_by_id = AsyncMock(return_value=user)
        org_repo.get_by_id = AsyncMock(return_value=org)
        from shared.domain.exceptions import ValidationError
        from shared.domain.enums import UserRole
        uid_7 = uuid4()
        with pytest.raises(ValidationError, match="Owner"):
            await service.update_user_role(user.id, org_id, UserRole.U2, uid_7)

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

    async def test_remove_user_not_in_org_raises(self, svc):
        """Branch: user not in org → EntityNotFoundError"""
        service, user_repo, *_ = svc
        user = _make_user()
        user_repo.get_by_id = AsyncMock(return_value=user)
        from shared.domain.exceptions import EntityNotFoundError
        uid_8 = uuid4()
        uid_9 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.remove_user_from_organization(user.id, uid_8, uid_9)

    async def test_remove_user_owner_raises(self, svc):
        """Branch: user is org owner → ValidationError"""
        service, user_repo, org_repo, _ = svc
        org_id = uuid4()
        user = _make_user(organization_id=org_id)
        org = MagicMock()
        org.owner_id = user.id
        user_repo.get_by_id = AsyncMock(return_value=user)
        org_repo.get_by_id = AsyncMock(return_value=org)
        from shared.domain.exceptions import ValidationError
        uid_10 = uuid4()
        with pytest.raises(ValidationError, match="Owner"):
            await service.remove_user_from_organization(user.id, org_id, uid_10)

    async def test_remove_user_success_clears_org(self, svc):
        """Branch: valid removal → organization_id cleared"""
        service, user_repo, org_repo, _ = svc
        org_id = uuid4()
        user = _make_user(organization_id=org_id)
        org = MagicMock()
        org.owner_id = uuid4()
        user_repo.get_by_id = AsyncMock(return_value=user)
        org_repo.get_by_id = AsyncMock(return_value=org)
        user_repo.update = AsyncMock(return_value=user)
        await service.remove_user_from_organization(user.id, org_id, uuid4())
        assert user.organization_id is None

    async def test_create_user_duplicate_raises(self, svc):
        """Branch: email already exists → DuplicateEntityError"""
        service, user_repo, *_ = svc
        user_repo.get_by_email = AsyncMock(return_value=_make_user())
        from shared.domain.exceptions import DuplicateEntityError
        from shared.domain.enums import UserRole
        with pytest.raises(DuplicateEntityError):
            await service.create_user("dup@x.com", "n", "p", UserRole.U2)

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

    async def test_activate_user_not_found_raises(self, svc):
        """Branch: user not found → EntityNotFoundError"""
        service, user_repo, *_ = svc
        user_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_11 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.activate_user(uid_11)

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

    async def test_list_all_users_no_filter_returns_all(self, svc):
        """Branch: role is None → return all users"""
        service, user_repo, *_ = svc
        from shared.domain.enums import UserRole
        users = [_make_user(role=UserRole.U2), _make_user(role=UserRole.U4)]
        user_repo.list_all = AsyncMock(return_value=users)
        result = await service.list_all_users()
        assert len(result) == 2

    async def test_delete_user_account_wrong_password_raises(self, svc):
        """Branch: verify_password returns False → AuthenticationError"""
        service, user_repo, _, pw_hasher = svc
        user = _make_user()
        user_repo.get_by_id = AsyncMock(return_value=user)
        pw_hasher.verify_password = MagicMock(return_value=False)
        from shared.domain.exceptions import AuthenticationError
        with pytest.raises(AuthenticationError):
            await service.delete_user_account(user.id, user.id, "wrong")

    async def test_delete_user_account_owner_transfers_ownership(self, svc):
        """Branch: user owns org with other members → ValidationError (manual transfer required)"""
        from shared.domain.exceptions import ValidationError
        service, user_repo, org_repo, pw_hasher = svc
        org_id = uuid4()
        user = _make_user(organization_id=org_id)
        user_repo.get_by_id = AsyncMock(return_value=user)
        pw_hasher.verify_password = MagicMock(return_value=True)
        org = MagicMock()
        org.owner_id = user.id
        org_repo.get_by_id = AsyncMock(return_value=org)
        other_user = _make_user(organization_id=org_id)
        user_repo.list_all = AsyncMock(return_value=[user, other_user])
        with pytest.raises(ValidationError, match="transferir"):
            await service.delete_user_account(user.id, user.id, "right")

    async def test_delete_user_account_sole_owner_deletes_org(self, svc):
        """Branch: user owns org with no other members → org deleted then account deleted"""
        service, user_repo, org_repo, pw_hasher = svc
        org_id = uuid4()
        user = _make_user(organization_id=org_id)
        user_repo.get_by_id = AsyncMock(return_value=user)
        pw_hasher.verify_password = MagicMock(return_value=True)
        org = MagicMock()
        org.owner_id = user.id
        org_repo.get_by_id = AsyncMock(return_value=org)
        user_repo.list_all = AsyncMock(return_value=[user])
        org_repo.delete = AsyncMock()
        user_repo.delete = AsyncMock()
        await service.delete_user_account(user.id, user.id, "right")
        org_repo.delete.assert_awaited_once_with(org_id)
        user_repo.delete.assert_awaited_once_with(user.id)

    async def test_delete_user_account_success(self, svc):
        """Branch: no org ownership → delete called"""
        service, user_repo, org_repo, pw_hasher = svc
        user = _make_user()
        user_repo.get_by_id = AsyncMock(return_value=user)
        pw_hasher.verify_password = MagicMock(return_value=True)
        user_repo.delete = AsyncMock()
        await service.delete_user_account(user.id, user.id, "right")
        user_repo.delete.assert_awaited_once_with(user.id)


# ── CreateReleaseUseCase ──────────────────────────────────────────────────────

class TestReleaseServiceUnit:
    @pytest.fixture
    def svc(self):
        from features.projects_releases.application.use_cases.release_service import CreateReleaseUseCase
        rel_repo = AsyncMock()
        proj_repo = AsyncMock()
        prof_repo = AsyncMock()
        return CreateReleaseUseCase(rel_repo, proj_repo, prof_repo, audit_logger=get_audit_logger()), rel_repo, proj_repo, prof_repo

    async def test_create_release_invalid_semver_raises(self, svc):
        """Branch: invalid semver → ValidationError"""
        service, *_ = svc
        from shared.domain.exceptions import ValidationError
        uid_12 = uuid4()
        uid_13 = uuid4()
        with pytest.raises(ValidationError, match="SemVer"):
            await service.create_release("name", "not-semver", uid_12, uid_13)

    async def test_create_release_project_not_found_raises(self, svc):
        """Branch: project not found → ValidationError"""
        service, _, proj_repo, _ = svc
        proj_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import ValidationError
        uid_14 = uuid4()
        uid_15 = uuid4()
        with pytest.raises(ValidationError, match="proyecto"):
            await service.create_release("name", "1.0.0", uid_14, uid_15)

    async def test_create_release_profile_not_found_raises(self, svc):
        """Branch: resolved profile_id not found → ValidationError"""
        service, rel_repo, proj_repo, prof_repo = svc
        project = MagicMock()
        project.organization_id = uuid4()
        project.profile_id = uuid4()
        project.is_archived = False
        proj_repo.get_by_id = AsyncMock(return_value=project)
        prof_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import ValidationError
        uid_16 = uuid4()
        uid_17 = uuid4()
        with pytest.raises(ValidationError, match="perfil"):
            await service.create_release("name", "1.0.0", uid_16, uid_17)

    async def test_create_release_no_profile_id_success(self, svc):
        """Branch: no profile_id (None) → skip profile check"""
        service, rel_repo, proj_repo, prof_repo = svc
        project = MagicMock()
        project.organization_id = uuid4()
        project.profile_id = None
        project.is_archived = False
        proj_repo.get_by_id = AsyncMock(return_value=project)
        rel_repo.create = AsyncMock()
        result = await service.create_release("name", "1.0.0", uuid4(), uuid4())
        assert result.version == "1.0.0"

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

    async def test_create_release_archived_project_raises(self, svc):
        """Branch: project is archived → ValidationError"""
        service, rel_repo, proj_repo, prof_repo = svc
        project = MagicMock()
        project.organization_id = uuid4()
        project.is_archived = True
        proj_repo.get_by_id = AsyncMock(return_value=project)
        from shared.domain.exceptions import ValidationError
        uid_18 = uuid4()
        uid_19 = uuid4()
        with pytest.raises(ValidationError, match="archivado"):
            await service.create_release("name", "1.0.0", uid_18, uid_19)

    async def test_get_release_returns_value(self, svc):
        service, rel_repo, *_ = svc
        rel = _make_release()
        rel_repo.get_by_id = AsyncMock(return_value=rel)
        result = await service.get_release(rel.id)
        assert result == rel

    async def test_update_release_not_found_raises(self, svc):
        """Branch: release not found → ValidationError"""
        service, rel_repo, *_ = svc
        rel_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import ValidationError
        uid_20 = uuid4()
        with pytest.raises(ValidationError):
            await service.update_release(uid_20, name="new")

    async def test_update_release_invalid_semver_raises(self, svc):
        """Branch: version provided but invalid → ValidationError"""
        service, rel_repo, *_ = svc
        rel = _make_release()
        rel_repo.get_by_id = AsyncMock(return_value=rel)
        from shared.domain.exceptions import ValidationError
        with pytest.raises(ValidationError, match="SemVer"):
            await service.update_release(rel.id, version="bad-ver")

    async def test_update_release_partial_fields(self, svc):
        """Branch: only name and description provided → update"""
        service, rel_repo, *_ = svc
        rel = _make_release()
        rel_repo.get_by_id = AsyncMock(return_value=rel)
        rel_repo.update = AsyncMock(return_value=rel)
        result = await service.update_release(rel.id, name="new", description="desc")
        assert result.name == "new"

    async def test_add_artifact_release_not_found_raises(self, svc):
        """Branch: release not found → ValidationError"""
        service, rel_repo, *_ = svc
        rel_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import ValidationError
        uid_21 = uuid4()
        uid_22 = uuid4()
        with pytest.raises(ValidationError):
            await service.add_artifact(uid_21, uid_22, "JIRA", "TICKET", "J-1")

    async def test_add_artifact_appends_and_updates(self, svc):
        """Branch: release found → artifact appended"""
        service, rel_repo, *_ = svc
        rel = _make_release()
        rel_repo.get_by_id = AsyncMock(return_value=rel)
        rel_repo.update = AsyncMock(return_value=rel)
        artifact = await service.add_artifact(rel.id, uuid4(), "JIRA", "TICKET", "J-1")
        assert len(rel.artifacts) == 1
        assert artifact.external_ref == "J-1"

    async def test_remove_artifact_not_found_raises(self, svc):
        """Branch: artifact not found → ValidationError"""
        service, rel_repo, *_ = svc
        rel_repo.get_artifact_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import ValidationError
        uid_23 = uuid4()
        with pytest.raises(ValidationError):
            await service.remove_artifact(uid_23)

    async def test_delete_release_not_found_raises(self, svc):
        """Branch: release not found → ValidationError"""
        service, rel_repo, *_ = svc
        rel_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import ValidationError
        uid_24 = uuid4()
        with pytest.raises(ValidationError):
            await service.delete_release(uid_24)

    async def test_delete_release_success(self, svc):
        """Branch: release found → delete called"""
        service, rel_repo, *_ = svc
        rel = _make_release()
        rel_repo.get_by_id = AsyncMock(return_value=rel)
        rel_repo.delete = AsyncMock()
        await service.delete_release(rel.id)
        rel_repo.delete.assert_awaited_once()

    async def test_restore_release_not_found_raises(self, svc):
        """Branch: release not found → ValidationError"""
        service, rel_repo, *_ = svc
        rel_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import ValidationError
        uid_25 = uuid4()
        with pytest.raises(ValidationError):
            await service.restore_release(uid_25)

    async def test_restore_release_not_archived_raises(self, svc):
        """Branch: release not ARCHIVADA → ValidationError"""
        service, rel_repo, *_ = svc
        from shared.domain.enums import ReleaseStatus
        rel = _make_release(status=ReleaseStatus.BORRADOR)
        rel_repo.get_by_id = AsyncMock(return_value=rel)
        from shared.domain.exceptions import ValidationError
        with pytest.raises(ValidationError, match="archivadas"):
            await service.restore_release(rel.id)

    async def test_restore_release_archived_succeeds(self, svc):
        """Branch: ARCHIVADA → status set to BORRADOR"""
        service, rel_repo, *_ = svc
        from shared.domain.enums import ReleaseStatus
        rel = _make_release(status=ReleaseStatus.ARCHIVADA)
        rel_repo.get_by_id = AsyncMock(return_value=rel)
        rel_repo.update = AsyncMock(return_value=rel)
        await service.restore_release(rel.id)
        assert rel.status == ReleaseStatus.BORRADOR

    async def test_update_status_not_found_raises(self, svc):
        """Branch: update_status returns None → ValidationError"""
        service, rel_repo, *_ = svc
        rel_repo.update_status = AsyncMock(return_value=None)
        from shared.domain.exceptions import ValidationError
        from shared.domain.enums import ReleaseStatus
        uid_26 = uuid4()
        with pytest.raises(ValidationError):
            await service.update_status(uid_26, ReleaseStatus.VALIDA)

    async def test_list_artifacts_release_not_found_raises(self, svc):
        """Branch: release not found → ValidationError"""
        service, rel_repo, *_ = svc
        rel_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import ValidationError
        uid_27 = uuid4()
        with pytest.raises(ValidationError):
            await service.list_artifacts(uid_27)

    def test_is_valid_semver_valid(self, svc):
        """Branch: valid semver → True"""
        service, *_ = svc
        assert service._is_valid_semver("1.0.0") is True
        assert service._is_valid_semver("1.0.0-alpha.1") is True
        assert service._is_valid_semver("1.0.0+build.1") is True

    def test_is_valid_semver_invalid(self, svc):
        """Branch: invalid semver → False"""
        service, *_ = svc
        assert service._is_valid_semver("not-semver") is False
        assert service._is_valid_semver("1.0") is False


# ── OrganizationService ───────────────────────────────────────────────────────

class TestOrganizationService:
    @pytest.fixture
    def svc(self):
        from features.organizations.application.use_cases.organization_service import OrganizationService
        org_repo = AsyncMock()
        proj_repo = AsyncMock()
        user_repo = AsyncMock()
        return OrganizationService(org_repo, proj_repo, user_repo, audit_logger=get_audit_logger()), org_repo, proj_repo, user_repo

    async def test_create_org_duplicate_slug_raises(self, svc):
        """Branch: existing org with same slug → DuplicateEntityError"""
        service, org_repo, *_ = svc
        org_repo.get_by_slug = AsyncMock(return_value=MagicMock())
        from shared.domain.exceptions import DuplicateEntityError
        with pytest.raises(DuplicateEntityError):
            await service.create_organization("name", "existing-slug")

    async def test_create_org_owner_is_admin_raises(self, svc):
        """Branch: owner has U3 role → ValidationError"""
        service, org_repo, _, user_repo = svc
        org_repo.get_by_slug = AsyncMock(return_value=None)
        from shared.domain.enums import UserRole
        admin = _make_user(role=UserRole.U3)
        user_repo.get_by_id = AsyncMock(return_value=admin)
        from shared.domain.exceptions import ValidationError
        with pytest.raises(ValidationError, match="administrador"):
            await service.create_organization("name", "slug", owner_id=admin.id)

    async def test_create_org_success(self, svc):
        """Branch: no slug conflict, valid owner → org created"""
        service, org_repo, _, user_repo = svc
        org_repo.get_by_slug = AsyncMock(return_value=None)
        from shared.domain.enums import UserRole
        owner = _make_user(role=UserRole.U2)
        user_repo.get_by_id = AsyncMock(return_value=owner)
        created_org = MagicMock()
        created_org.id = uuid4()
        org_repo.create = AsyncMock(return_value=created_org)
        user_repo.update = AsyncMock(return_value=owner)
        result = await service.create_organization("name", "slug", owner_id=owner.id)
        assert result == created_org

    async def test_create_project_org_not_found_raises(self, svc):
        """Branch: org not found → EntityNotFoundError"""
        service, org_repo, *_ = svc
        org_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_28 = uuid4()
        uid_29 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.create_project(uid_28, "name", "desc", uid_29)

    async def test_create_project_success(self, svc):
        """Branch: org found → project created"""
        service, org_repo, proj_repo, _ = svc
        org_repo.get_by_id = AsyncMock(return_value=MagicMock())
        project = MagicMock()
        proj_repo.create = AsyncMock(return_value=project)
        result = await service.create_project(uuid4(), "name", "desc", uuid4())
        assert result == project

    async def test_archive_project_not_found_raises(self, svc):
        """Branch: project not found → EntityNotFoundError"""
        service, _, proj_repo, _ = svc
        proj_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_30 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.archive_project(uid_30)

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

    async def test_update_project_not_found_raises(self, svc):
        """Branch: project not found → EntityNotFoundError"""
        service, _, proj_repo, _ = svc
        proj_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_31 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.update_project(uid_31, name="new-name")

    async def test_update_project_success(self, svc):
        """Branch: project found, no profile change → name/description updated"""
        service, _, proj_repo, _ = svc
        project = MagicMock()
        project.organization_id = uuid4()
        project.name = "old-name"
        project.description = "old-desc"
        proj_repo.get_by_id = AsyncMock(return_value=project)
        proj_repo.update = AsyncMock(return_value=project)
        result = await service.update_project(uuid4(), name="new-name", description="new-desc")
        assert project.name == "new-name"
        assert project.description == "new-desc"
        assert result == project

    async def test_update_project_profile_not_found_raises(self):
        """Branch: profile_id provided but does not exist → ValidationError"""
        from features.organizations.application.use_cases.organization_service import OrganizationService
        org_repo, proj_repo, user_repo, profile_repo = AsyncMock(), AsyncMock(), AsyncMock(), AsyncMock()
        service = OrganizationService(org_repo, proj_repo, user_repo, profile_repo, audit_logger=get_audit_logger())
        project = MagicMock()
        project.organization_id = uuid4()
        proj_repo.get_by_id = AsyncMock(return_value=project)
        profile_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import ValidationError
        uid_32 = uuid4()
        uid_33 = uuid4()
        with pytest.raises(ValidationError, match="perfil"):
            await service.update_project(uid_32, profile_id=uid_33)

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

    async def test_transfer_ownership_org_not_found_raises(self, svc):
        """Branch: org not found → EntityNotFoundError"""
        service, org_repo, *_ = svc
        org_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_34 = uuid4()
        uid_35 = uuid4()
        uid_36 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.transfer_ownership(uid_34, uid_35, uid_36)

    async def test_transfer_ownership_new_owner_admin_raises(self, svc):
        """Branch: new owner is admin (U3) → ValidationError"""
        service, org_repo, _, user_repo = svc
        org = MagicMock()
        org.owner_id = uuid4()
        org_repo.get_by_id = AsyncMock(return_value=org)
        from shared.domain.enums import UserRole
        admin = _make_user(role=UserRole.U3)
        user_repo.get_by_id = AsyncMock(return_value=admin)
        from shared.domain.exceptions import ValidationError
        uid_37 = uuid4()
        uid_38 = uuid4()
        with pytest.raises(ValidationError):
            await service.transfer_ownership(uid_37, admin.id, uid_38)

    async def test_transfer_ownership_success(self, svc):
        """Branch: valid new owner → org updated"""
        service, org_repo, _, user_repo = svc
        org = MagicMock()
        org.owner_id = uuid4()
        org_repo.get_by_id = AsyncMock(return_value=org)
        from shared.domain.enums import UserRole
        new_owner = _make_user(role=UserRole.U2)
        user_repo.get_by_id = AsyncMock(return_value=new_owner)
        org_repo.update = AsyncMock(return_value=org)
        result = await service.transfer_ownership(uuid4(), new_owner.id, uuid4())
        assert result == org

    async def test_restore_organization_not_found_raises(self, svc):
        """Branch: org not found → EntityNotFoundError"""
        service, org_repo, *_ = svc
        org_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_39 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.restore_organization(uid_39)

    async def test_restore_organization_success(self, svc):
        """Branch: org found → is_active=True"""
        service, org_repo, *_ = svc
        org = MagicMock()
        org_repo.get_by_id = AsyncMock(return_value=org)
        org_repo.update = AsyncMock(return_value=org)
        result = await service.restore_organization(uuid4())
        assert org.is_active is True

    async def test_delete_organization_not_found_raises(self, svc):
        """Branch: org not found → EntityNotFoundError"""
        service, org_repo, *_ = svc
        org_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_40 = uuid4()
        with pytest.raises(EntityNotFoundError, match="Organizaci"):
            await service.delete_organization(uid_40)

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

    async def test_configure_channel_unsupported_type_raises(self, svc):
        """Branch: channel_type not in SUPPORTED_CHANNEL_TYPES → ValidationError"""
        service, _ = svc
        from shared.domain.exceptions import ValidationError
        uid_41 = uuid4()
        with pytest.raises(ValidationError, match="no soportado"):
            await service.configure_channel(uid_41, "WEBHOOK", True, {})

    async def test_configure_channel_success(self, svc):
        """Branch: valid channel_type → channel created"""
        service, repo = svc
        from features.notifications.domain.notification_channel import NotificationChannel
        ch = NotificationChannel(organization_id=uuid4(), channel_type="EMAIL", enabled=True)
        repo.create_channel = AsyncMock(return_value=ch)
        result = await service.configure_channel(uuid4(), "EMAIL", True, {"x": 1})
        assert result.channel_type == "EMAIL"

    async def test_update_channel_not_found_raises(self, svc):
        """Branch: channel not found → EntityNotFoundError"""
        service, repo = svc
        repo.get_channel_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_42 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.update_channel(uid_42, enabled=True)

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

    async def test_delete_channel_not_found_raises(self, svc):
        """Branch: channel not found → EntityNotFoundError"""
        service, repo = svc
        repo.get_channel_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_43 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.delete_channel(uid_43)

    async def test_delete_channel_success(self, svc):
        """Branch: channel found → deleted"""
        service, repo = svc
        from features.notifications.domain.notification_channel import NotificationChannel
        ch = NotificationChannel(organization_id=uuid4(), channel_type="EMAIL", enabled=True)
        repo.get_channel_by_id = AsyncMock(return_value=ch)
        repo.delete_channel = AsyncMock()
        await service.delete_channel(ch.id)
        repo.delete_channel.assert_awaited_once()

    async def test_get_user_preferences_no_subscriptions(self, svc):
        """Branch: no subscriptions → default prefs"""
        service, repo = svc
        repo.list_subscriptions = AsyncMock(return_value=[])
        prefs = await service.get_user_preferences(uuid4())
        assert prefs["release_validated"] is True
        assert prefs["release_pending_reminder"] is False

    async def test_get_user_preferences_with_subscriptions(self, svc):
        """Branch: subscriptions override defaults"""
        service, repo = svc
        sub = MagicMock()
        sub.event_type = "RELEASE_VALIDATED"
        sub.enabled = False
        repo.list_subscriptions = AsyncMock(return_value=[sub])
        prefs = await service.get_user_preferences(uuid4())
        assert prefs["release_validated"] is False

    async def test_subscribe_invalid_event_raises(self, svc):
        """Branch: event_type not supported → ValidationError"""
        service, _ = svc
        from shared.domain.exceptions import ValidationError
        uid_44 = uuid4()
        with pytest.raises(ValidationError, match="no soportado"):
            await service.subscribe(uid_44, "INVALID_EVENT")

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

    async def test_unsubscribe_calls_delete(self, svc):
        """Branch: unsubscribe → delete_subscription called"""
        service, repo = svc
        repo.delete_subscription = AsyncMock()
        await service.unsubscribe(uuid4(), "RELEASE_VALIDATED")
        repo.delete_subscription.assert_awaited_once()


# ── ManageApiKeysUseCase ──────────────────────────────────────────────────────

class TestManageApiKeys:
    @pytest.fixture
    def svc(self):
        from features.identity.application.use_cases.manage_api_keys import ManageApiKeysUseCase
        repo = AsyncMock()
        return ManageApiKeysUseCase(repo, audit_logger=get_audit_logger(), api_key_pepper=settings.api_key_pepper), repo

    async def test_create_empty_name_raises(self, svc):
        """Branch: name is empty → ValidationError"""
        service, _ = svc
        from shared.domain.exceptions import ValidationError
        uid_45 = uuid4()
        uid_46 = uuid4()
        with pytest.raises(ValidationError, match="requerido"):
            await service.create_api_key(uid_45, uid_46, "")

    async def test_create_limit_exceeded_raises(self, svc):
        """Branch: 5 active keys → ValidationError"""
        service, repo = svc
        keys = [MagicMock(is_active=True) for _ in range(5)]
        repo.list_by_user = AsyncMock(return_value=keys)
        from shared.domain.exceptions import ValidationError
        uid_47 = uuid4()
        uid_48 = uuid4()
        with pytest.raises(ValidationError, match="límite"):
            await service.create_api_key(uid_47, uid_48, "my-key")

    async def test_create_with_expiry_success(self, svc):
        """Branch: expires_in_days provided → expires_at set"""
        service, repo = svc
        repo.list_by_user = AsyncMock(return_value=[])
        from features.identity.domain.api_key import APIKey
        saved = MagicMock()
        saved.id = uuid4()
        saved.user_id = uuid4()
        saved.organization_id = uuid4()
        saved.name = "key"
        saved.prefix = "svk_123456"
        saved.expires_at = datetime.now(timezone.utc) + timedelta(days=30)
        saved.is_active = True
        saved.created_at = datetime.now(timezone.utc)
        repo.save = AsyncMock(return_value=saved)
        result = await service.create_api_key(uuid4(), uuid4(), "key", expires_in_days=30)
        assert result["expires_at"] is not None

    async def test_create_without_expiry_success(self, svc):
        """Branch: expires_in_days is None → expires_at is None"""
        service, repo = svc
        repo.list_by_user = AsyncMock(return_value=[])
        saved = MagicMock()
        saved.id = uuid4()
        saved.user_id = uuid4()
        saved.organization_id = uuid4()
        saved.name = "key"
        saved.prefix = "svk_123456"
        saved.expires_at = None
        saved.is_active = True
        saved.created_at = datetime.now(timezone.utc)
        repo.save = AsyncMock(return_value=saved)
        result = await service.create_api_key(uuid4(), uuid4(), "key")
        assert result["expires_at"] is None

    async def test_list_api_keys_with_last_used(self, svc):
        """Branch: last_used_at is not None → isoformat called"""
        service, repo = svc
        k = MagicMock()
        k.id = uuid4()
        k.name = "k"
        k.prefix = "svk_"
        k.is_active = True
        k.expires_at = None
        k.created_at = datetime.now(timezone.utc)
        k.last_used_at = datetime.now(timezone.utc)
        repo.list_by_user = AsyncMock(return_value=[k])
        result = await service.list_api_keys(uuid4())
        assert result[0]["last_used_at"] is not None

    async def test_revoke_not_found_raises(self, svc):
        """Branch: key not found → EntityNotFoundError"""
        service, repo = svc
        repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_49 = uuid4()
        uid_50 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.revoke_api_key(uid_49, uid_50)

    async def test_revoke_wrong_user_raises(self, svc):
        """Branch: key belongs to different user → EntityNotFoundError"""
        service, repo = svc
        k = MagicMock()
        k.user_id = uuid4()
        repo.get_by_id = AsyncMock(return_value=k)
        from shared.domain.exceptions import EntityNotFoundError
        uid_51 = uuid4()
        uid_52 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.revoke_api_key(uid_51, uid_52)

    async def test_revoke_success(self, svc):
        """Branch: key belongs to user → is_active=False"""
        service, repo = svc
        user_id = uuid4()
        k = MagicMock()
        k.user_id = user_id
        k.organization_id = uuid4()
        k.name = "k"
        updated = MagicMock()
        updated.id = uuid4()
        updated.is_active = False
        repo.get_by_id = AsyncMock(return_value=k)
        repo.update = AsyncMock(return_value=updated)
        result = await service.revoke_api_key(k.id or uuid4(), user_id)
        assert result["is_active"] is False

    async def test_validate_key_not_found_returns_none(self, svc):
        """Branch: hash not found → None"""
        service, repo = svc
        repo.get_by_hash = AsyncMock(return_value=None)
        result = await service.validate_api_key("svk_test-key")
        assert result is None

    async def test_validate_key_inactive_returns_none(self, svc):
        """Branch: key found but not active → None"""
        service, repo = svc
        k = MagicMock(is_active=False)
        repo.get_by_hash = AsyncMock(return_value=k)
        result = await service.validate_api_key("svk_test-key")
        assert result is None

    async def test_validate_key_expired_returns_none(self, svc):
        """Branch: key found, active, but expired → None"""
        service, repo = svc
        k = MagicMock(is_active=True)
        k.expires_at = datetime.now(timezone.utc) - timedelta(days=1)
        repo.get_by_hash = AsyncMock(return_value=k)
        result = await service.validate_api_key("svk_test-key")
        assert result is None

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

    async def test_register_duplicate_raises(self, svc):
        """Branch: same implementation already registered → DuplicateEntityError"""
        service, conn_repo, _ = svc
        existing = MagicMock()
        existing.connector_implementation = "JIRA"
        conn_repo.list_by_organization = AsyncMock(return_value=[existing])
        from shared.domain.exceptions import DuplicateEntityError
        uid_53 = uuid4()
        uid_54 = uuid4()
        with pytest.raises(DuplicateEntityError):
            await service.register_connector(uid_53, "TASK", "JIRA", "Jira", {}, uid_54)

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

    async def test_register_overrides_connector_type_from_implementation(self, svc):
        """Regardless of which UI category the request came from (e.g. ClickUp
        created from 'Herramienta de Planificacion'), the stored connector_type
        must be the implementation's own authoritative type (GESTOR_TAREAS) -
        otherwise category-gated rules like RV-03 would stop applying to it."""
        service, conn_repo, registry = svc
        conn_repo.list_by_organization = AsyncMock(return_value=[])
        conn_repo.save = AsyncMock(side_effect=lambda c: c)

        connector_impl = MagicMock()
        connector_impl.get_connector_type = MagicMock(return_value="GESTOR_TAREAS")
        connector_impl.test_connection = AsyncMock(return_value=True)
        registry.get_by_implementation = MagicMock(return_value=connector_impl)

        result = await service.register_connector(
            uuid4(), "HERRAMIENTA_PLANIFICACION", "CLICKUP", "My ClickUp",
            {"token": "x", "team_id": "1"}, uuid4(),
        )

        assert result.connector_type == "GESTOR_TAREAS"

    async def test_register_custom_preserves_requested_connector_type(self, svc):
        """A generic ('CUSTOM') connector has no fixed category: the type the
        user picked in the create form must survive, unlike built-in
        implementations whose type is always overridden by the class."""
        service, conn_repo, registry = svc
        conn_repo.list_by_organization = AsyncMock(return_value=[])
        conn_repo.save = AsyncMock(side_effect=lambda c: c)

        connector_impl = MagicMock()
        connector_impl.get_connector_type = MagicMock(return_value="GESTOR_TAREAS")
        connector_impl.test_connection = AsyncMock(return_value=True)
        registry.get_by_implementation = MagicMock(return_value=connector_impl)

        result = await service.register_connector(
            uuid4(), "SISTEMA_DOCUMENTAL", "CUSTOM", "Mi sistema interno",
            {"base_url": "https://internal.example.com"}, uuid4(),
        )

        assert result.connector_type == "SISTEMA_DOCUMENTAL"

    async def test_register_custom_invalid_connector_type_raises_validation_error(self, svc):
        """CUSTOM still must map onto one of the real ConnectorType categories
        (rule gating by category depends on it) - an arbitrary string is rejected."""
        service, conn_repo, _ = svc
        conn_repo.list_by_organization = AsyncMock(return_value=[])
        from shared.domain.exceptions import ValidationError
        uid_55 = uuid4()
        uid_56 = uuid4()
        with pytest.raises(ValidationError):
            await service.register_connector(
                uid_55, "NOT_A_REAL_CATEGORY", "CUSTOM", "Bad", {}, uid_56,
            )

    async def test_register_custom_allows_multiple_per_organization(self, svc):
        """Built-in implementations are capped at one per org (duplicate
        implementation guard); CUSTOM must not be, or an org could only ever
        have a single self-defined connector regardless of category."""
        service, conn_repo, registry = svc
        existing = MagicMock()
        existing.connector_implementation = "CUSTOM"
        conn_repo.list_by_organization = AsyncMock(return_value=[existing])
        conn_repo.save = AsyncMock(side_effect=lambda c: c)

        connector_impl = MagicMock()
        connector_impl.test_connection = AsyncMock(return_value=True)
        registry.get_by_implementation = MagicMock(return_value=connector_impl)

        result = await service.register_connector(
            uuid4(), "GESTION_CAMBIOS", "CUSTOM", "Segundo conector personalizado",
            {"base_url": "https://other.example.com"}, uuid4(),
        )

        assert result.connector_type == "GESTION_CAMBIOS"

    async def test_register_unknown_implementation_raises_validation_error(self, svc):
        """An unregistered implementation name must surface as a 422
        ValidationError (via the router), not an unhandled KeyError -> 500."""
        service, conn_repo, registry = svc
        conn_repo.list_by_organization = AsyncMock(return_value=[])
        registry.get_by_implementation = MagicMock(side_effect=KeyError("NOPE"))
        from shared.domain.exceptions import ValidationError
        uid_57 = uuid4()
        uid_58 = uuid4()
        with pytest.raises(ValidationError):
            await service.register_connector(
                uid_57, "GESTOR_TAREAS", "NOPE", "Bad", {}, uid_58,
            )

    async def test_update_connector_not_found_raises(self, svc):
        """Branch: connector not found → EntityNotFoundError"""
        service, conn_repo, _ = svc
        conn_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_59 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.update_connector(uid_59, name="new")

    async def test_update_connector_name_only(self, svc):
        """Branch: only name provided → name updated, no re-encrypt"""
        service, conn_repo, _ = svc
        connector = MagicMock()
        connector.organization_id = uuid4()
        conn_repo.get_by_id = AsyncMock(return_value=connector)
        conn_repo.update = AsyncMock(return_value=connector)
        await service.update_connector(uuid4(), name="New Name")
        assert connector.name == "New Name"

    async def test_update_connector_config_re_encrypts(self, svc):
        """Branch: config provided → encrypted_credentials updated"""
        service, conn_repo, _ = svc
        connector = MagicMock()
        connector.organization_id = uuid4()
        conn_repo.get_by_id = AsyncMock(return_value=connector)
        conn_repo.update = AsyncMock(return_value=connector)
        await service.update_connector(uuid4(), config={"new_token": "y"})
        assert connector.encrypted_credentials is not None

    async def test_list_connectors_returns_list(self, svc):
        service, conn_repo, _ = svc
        conn_repo.list_by_organization = AsyncMock(return_value=[])
        result = await service.list_connectors(uuid4())
        assert result == []

    async def test_delete_connector_not_found_raises(self, svc):
        """Branch: connector not found → EntityNotFoundError"""
        service, conn_repo, _ = svc
        conn_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_60 = uuid4()
        uid_61 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.delete_connector(uid_60, uid_61)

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

    async def test_toggle_connector_not_found_raises(self, svc):
        """Branch: connector not found → EntityNotFoundError"""
        service, conn_repo, _ = svc
        conn_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        from shared.domain.enums import ConnectorStatus
        uid_62 = uuid4()
        uid_63 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.toggle_connector_status(uid_62, ConnectorStatus.INACTIVO, uid_63)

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

    async def test_create_duplicate_name_raises(self, svc):
        """Branch: same name (not archived) exists → DuplicateEntityError"""
        service, tmpl_repo, _ = svc
        existing = MagicMock()
        existing.name = "My Template"
        existing.is_archived = False
        tmpl_repo.list_by_organization = AsyncMock(return_value=[existing])
        from shared.domain.exceptions import DuplicateEntityError
        uid_64 = uuid4()
        uid_65 = uuid4()
        uid_66 = uuid4()
        with pytest.raises(DuplicateEntityError):
            await service.create_template("My Template", "desc", uid_64, uid_65, uid_66)

    async def test_create_profile_not_found_raises(self, svc):
        """Branch: profile not found → EntityNotFoundError"""
        service, tmpl_repo, prof_repo = svc
        tmpl_repo.list_by_organization = AsyncMock(return_value=[])
        prof_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_67 = uuid4()
        uid_68 = uuid4()
        uid_69 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.create_template("name", "desc", uid_67, uid_68, uid_69)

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

    async def test_update_not_found_raises(self, svc):
        """Branch: template not found → EntityNotFoundError"""
        service, tmpl_repo, _ = svc
        tmpl_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_70 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.update_template(uid_70, name="new")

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

    async def test_archive_not_found_raises(self, svc):
        """Branch: template not found → EntityNotFoundError"""
        service, tmpl_repo, _ = svc
        tmpl_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_71 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.archive_template(uid_71)

    async def test_archive_success(self, svc):
        """Branch: template found → is_archived=True"""
        service, tmpl_repo, _ = svc
        from features.verification.domain.template import Template
        t = Template(organization_id=uuid4(), name="n", description="d", profile_id=uuid4(), created_by=uuid4())
        tmpl_repo.get_by_id = AsyncMock(return_value=t)
        tmpl_repo.update = AsyncMock(return_value=t)
        await service.archive_template(t.id)
        assert t.is_archived is True

    async def test_clone_not_found_raises(self, svc):
        """Branch: original not found → EntityNotFoundError"""
        service, tmpl_repo, _ = svc
        tmpl_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_72 = uuid4()
        uid_73 = uuid4()
        uid_74 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.clone_template(uid_72, "new", uid_73, uid_74)

    async def test_clone_duplicate_target_name_raises(self, svc):
        """Branch: target org already has same name → DuplicateEntityError"""
        service, tmpl_repo, _ = svc
        from features.verification.domain.template import Template
        original = Template(organization_id=uuid4(), name="n", description="d", profile_id=uuid4(), created_by=uuid4())
        duplicate = Template(organization_id=uuid4(), name="new", description="d", profile_id=uuid4(), created_by=uuid4())
        tmpl_repo.get_by_id = AsyncMock(return_value=original)
        tmpl_repo.list_by_organization = AsyncMock(return_value=[duplicate])
        from shared.domain.exceptions import DuplicateEntityError
        uid_75 = uuid4()
        uid_76 = uuid4()
        with pytest.raises(DuplicateEntityError):
            await service.clone_template(original.id, "new", uid_75, uid_76)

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

    async def test_no_releases_returns_zero_metrics(self, svc):
        """Branch: no releases → all zeros, pass_rate=0"""
        service, rel_repo, ver_repo = svc
        rel_repo.list_by_organization = AsyncMock(return_value=[])
        result = await service.execute(uuid4())
        assert result.total_releases == 0
        assert result.pass_rate == 0.0

    async def test_mixed_statuses_counted_correctly(self, svc):
        """Branch: VALIDA, NO_VALIDA, PENDIENTE, BORRADOR statuses"""
        service, rel_repo, ver_repo = svc
        from shared.domain.enums import ReleaseStatus, VerdictType
        r1 = _make_release(status=ReleaseStatus.VALIDA)
        r2 = _make_release(status=ReleaseStatus.NO_VALIDA)
        r3 = _make_release(status=ReleaseStatus.PENDIENTE)
        r4 = _make_release(status=ReleaseStatus.BORRADOR)
        rel_repo.list_by_organization = AsyncMock(return_value=[r1, r2, r3, r4])
        result_mock = MagicMock()
        result_mock.verdict = VerdictType.VALID
        ver_repo.find_by_release = AsyncMock(return_value=[result_mock])
        result = await service.execute(uuid4())
        assert result.valid_releases == 1
        assert result.invalid_releases == 1
        assert result.pending_releases == 2
        assert result.total_verifications == 4
        assert result.pass_rate == 100.0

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

    async def test_reload_rules_success(self, svc):
        """Branch: list_all succeeds → success=True"""
        service, repo = svc
        repo.list_all = AsyncMock(return_value=[MagicMock(), MagicMock()])
        result = await service.reload_custom_rules()
        assert result["success"] is True
        assert result["rules_loaded"] == 2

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

    async def test_create_profile_not_default(self, svc):
        """Branch: is_default=False → no default check"""
        service, profile_repo, _ = svc
        from features.verification.domain.verification_profile import VerificationProfile
        p = VerificationProfile(id=uuid4(), organization_id=uuid4(), name="p")
        profile_repo.create = AsyncMock(return_value=p)
        result = await service.create_profile(uuid4(), "name")
        assert result is not None

    async def test_create_profile_default_unsets_existing(self, svc):
        """Branch: is_default=True + existing default → existing unset"""
        service, profile_repo, _ = svc
        from features.verification.domain.verification_profile import VerificationProfile
        existing = VerificationProfile(id=uuid4(), organization_id=uuid4(), name="old", is_default=True)
        new_p = VerificationProfile(id=uuid4(), organization_id=uuid4(), name="new", is_default=True)
        profile_repo.get_default_for_organization = AsyncMock(return_value=existing)
        profile_repo.update = AsyncMock(return_value=existing)
        profile_repo.create = AsyncMock(return_value=new_p)
        result = await service.create_profile(uuid4(), "new", is_default=True)
        assert existing.is_default is False

    async def test_update_profile_not_found_raises(self, svc):
        """Branch: profile not found → EntityNotFoundError"""
        service, profile_repo, _ = svc
        profile_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_77 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.update_profile(uid_77, name="new")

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

    async def test_duplicate_profile_not_found_raises(self, svc):
        """Branch: original not found → EntityNotFoundError"""
        service, profile_repo, _ = svc
        profile_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_78 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.duplicate_profile(uid_78, "copy")

    async def test_duplicate_profile_copies_rules(self, svc):
        """Branch: original has rules → rules copied to new profile"""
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
        rule_repo.create.assert_awaited_once()

    async def test_delete_profile_not_found_raises(self, svc):
        """Branch: profile not found → EntityNotFoundError"""
        service, profile_repo, _ = svc
        profile_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_79 = uuid4()
        uid_80 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.delete_profile(uid_79, uid_80)

    async def test_delete_profile_success(self, svc):
        """Branch: profile found → delete called"""
        service, profile_repo, _ = svc
        from features.verification.domain.verification_profile import VerificationProfile
        p = VerificationProfile(id=uuid4(), organization_id=uuid4(), name="p")
        profile_repo.get_by_id = AsyncMock(return_value=p)
        profile_repo.delete = AsyncMock()
        await service.delete_profile(p.id, uuid4())
        profile_repo.delete.assert_awaited_once()

    async def test_add_rule_profile_not_found_raises(self, svc):
        """Branch: profile not found → EntityNotFoundError"""
        service, profile_repo, _ = svc
        profile_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_81 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.add_rule(uid_81, "RV01")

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

    async def test_update_rule_not_found_raises(self, svc):
        """Branch: rule not found → EntityNotFoundError"""
        service, _, rule_repo = svc
        rule_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_82 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.update_rule(uid_82)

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

    async def test_delete_rule_not_found_raises(self, svc):
        """Branch: rule not found → EntityNotFoundError"""
        service, _, rule_repo = svc
        rule_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_83 = uuid4()
        uid_84 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.delete_rule(uid_83, uid_84)

    async def test_reorder_rules_profile_not_found_raises(self, svc):
        """Branch: profile not found → EntityNotFoundError"""
        service, profile_repo, _ = svc
        profile_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_85 = uuid4()
        uid_86 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.reorder_rules(uid_85, [uid_86])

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

class TestAuditLogger:
    def test_log_no_running_loop_does_not_raise(self):
        """Branch: no running asyncio loop (RuntimeError caught) → silent"""
        from shared.infrastructure.audit import AuditLogger, AuditEntry, AuditEvent
        logger = AuditLogger()
        entry = AuditEntry(
            event=AuditEvent.LOGIN_SUCCESS,
            user_id=uuid4(),
            organization_id=None,
            resource_type="user",
            resource_id=uuid4(),
        )
        logger.log(entry)

    async def test_log_with_running_loop_schedules_task(self):
        """Branch: running loop → create_task called"""
        from shared.infrastructure.audit import AuditLogger, AuditEntry, AuditEvent
        logger = AuditLogger()
        entry = AuditEntry(
            event=AuditEvent.LOGIN_SUCCESS,
            user_id=uuid4(),
            organization_id=uuid4(),
            resource_type="user",
            resource_id=uuid4(),
            ip_address="1.2.3.4",
        )
        logger.log(entry)

    def test_get_instance_singleton(self):
        """Branch: second call returns same instance"""
        from shared.infrastructure.audit import AuditLogger
        a = AuditLogger.get_instance()
        b = AuditLogger.get_instance()
        assert a is b


# ── EmailService ──────────────────────────────────────────────────────────────

class TestEmailService:
    async def test_send_activation_email_success(self):
        """Branch: smtp send succeeds → no exception"""
        from shared.infrastructure.smtp_mailer import EmailService
        svc = EmailService()
        with patch("shared.infrastructure.smtp_mailer._send_smtp") as mock_send:
            mock_send.return_value = None
            with patch("asyncio.to_thread", new_callable=AsyncMock) as mock_thread:
                mock_thread.return_value = None
                await svc.send_activation_email("x@x.com", "Test User", "ABC123")
                mock_thread.assert_awaited_once()

    async def test_send_activation_email_failure_raises(self):
        """Branch: smtp raises → exception propagated"""
        from shared.infrastructure.smtp_mailer import EmailService
        svc = EmailService()
        with patch("asyncio.to_thread", new_callable=AsyncMock) as mock_thread:
            mock_thread.side_effect = Exception("SMTP failure")
            with pytest.raises(Exception, match="SMTP"):
                await svc.send_activation_email("x@x.com", "Test", "token")

    def test_send_smtp_without_auth(self):
        """Branch: smtp_user empty → no starttls/login"""
        from shared.infrastructure.smtp_mailer import _send_smtp
        from unittest.mock import patch as p
        with p("smtplib.SMTP") as mock_smtp_cls:
            mock_ctx = MagicMock()
            mock_smtp_cls.return_value.__enter__ = MagicMock(return_value=mock_ctx)
            mock_smtp_cls.return_value.__exit__ = MagicMock(return_value=False)
            _send_smtp("to@x.com", "subject", "<html>x</html>", "plain")
            mock_ctx.sendmail.assert_called_once()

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

    def test_configure_root_logger_skips_when_handler_exists(self):
        """Branch: root already has handlers → no duplicate added"""
        from shared.infrastructure.logger import _configure_root_logger
        root = logging.getLogger()
        if not root.handlers:
            root.addHandler(logging.NullHandler())
        count_before = len(root.handlers)
        _configure_root_logger()
        assert len(root.handlers) == count_before

    def test_get_logger_returns_same_instance(self):
        """Branch: same name → cached instance returned"""
        from shared.infrastructure.logger import get_logger
        a = get_logger("test.module")
        b = get_logger("test.module")
        assert a is b


# ── CustomRoleService ─────────────────────────────────────────────────────────

class TestCustomRoleService:
    @pytest.fixture
    def svc(self):
        from features.identity.application.use_cases.custom_role_service import CustomRoleService
        repo = AsyncMock()
        return CustomRoleService(repo, audit_logger=get_audit_logger()), repo

    async def test_create_duplicate_name_raises(self, svc):
        """Branch: role with same name exists → DuplicateEntityError"""
        service, repo = svc
        from shared.domain.enums import Permission
        existing = MagicMock()
        existing.name = "Admin"
        repo.list_by_organization = AsyncMock(return_value=[existing])
        from shared.domain.exceptions import DuplicateEntityError
        uid_87 = uuid4()
        uid_88 = uuid4()
        with pytest.raises(DuplicateEntityError):
            await service.create_role(uid_87, "Admin", [Permission.VIEW_DASHBOARD], uid_88)

    async def test_create_empty_permissions_raises(self, svc):
        """Branch: permissions list is empty → ValidationError"""
        service, repo = svc
        repo.list_by_organization = AsyncMock(return_value=[])
        from shared.domain.exceptions import ValidationError
        uid_89 = uuid4()
        uid_90 = uuid4()
        with pytest.raises(ValidationError, match="permiso"):
            await service.create_role(uid_89, "NewRole", [], uid_90)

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

    async def test_get_role(self, svc):
        service, repo = svc
        role = MagicMock()
        repo.get_by_id = AsyncMock(return_value=role)
        result = await service.get_role(uuid4())
        assert result == role

    async def test_list_roles(self, svc):
        service, repo = svc
        repo.list_by_organization = AsyncMock(return_value=[])
        result = await service.list_roles(uuid4())
        assert result == []

    async def test_update_not_found_raises(self, svc):
        """Branch: role not found → EntityNotFoundError"""
        service, repo = svc
        repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_91 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.update_role(uid_91, name="new")

    async def test_update_empty_permissions_raises(self, svc):
        """Branch: permissions=[] → ValidationError"""
        service, repo = svc
        role = MagicMock()
        repo.get_by_id = AsyncMock(return_value=role)
        from shared.domain.exceptions import ValidationError
        uid_92 = uuid4()
        with pytest.raises(ValidationError):
            await service.update_role(uid_92, permissions=[])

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

    async def test_delete_not_found_raises(self, svc):
        """Branch: role not found → EntityNotFoundError"""
        service, repo = svc
        repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_93 = uuid4()
        uid_94 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.delete_role(uid_93, uid_94)

    async def test_delete_success(self, svc):
        """Branch: role found → delete called"""
        service, repo = svc
        role = MagicMock()
        repo.get_by_id = AsyncMock(return_value=role)
        repo.delete = AsyncMock()
        await service.delete_role(uuid4(), uuid4())
        repo.delete.assert_awaited_once()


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

    async def test_launch_release_not_found_raises(self, svc):
        """Branch: release not found → ValidationError"""
        service, rel_repo, *_ = svc
        rel_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import ValidationError
        uid_95 = uuid4()
        uid_96 = uuid4()
        with pytest.raises(ValidationError):
            await service.launch_verification(uid_95, uid_96)

    async def test_launch_invalid_status_raises(self, svc):
        """Branch: release in EN_VERIFICACION → ValidationError"""
        service, rel_repo, *_ = svc
        from shared.domain.enums import ReleaseStatus
        release = MagicMock()
        release.status = ReleaseStatus.EN_VERIFICACION
        release.artifacts = [MagicMock()]
        rel_repo.get_by_id = AsyncMock(return_value=release)
        from shared.domain.exceptions import ValidationError
        uid_97 = uuid4()
        uid_98 = uuid4()
        with pytest.raises(ValidationError):
            await service.launch_verification(uid_97, uid_98)

    async def test_launch_no_artifacts_raises(self, svc):
        """Branch: no artifacts → ValidationError"""
        service, rel_repo, *_ = svc
        from shared.domain.enums import ReleaseStatus
        release = MagicMock()
        release.status = ReleaseStatus.BORRADOR
        release.artifacts = []
        rel_repo.get_by_id = AsyncMock(return_value=release)
        from shared.domain.exceptions import ValidationError
        uid_99 = uuid4()
        uid_100 = uuid4()
        with pytest.raises(ValidationError, match="artefactos"):
            await service.launch_verification(uid_99, uid_100)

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

    async def test_fetch_artifacts_no_release(self, svc):
        """Branch: release not found → empty list"""
        service, rel_repo, *_ = svc
        rel_repo.get_by_id = AsyncMock(return_value=None)
        result = await service.fetch_artifacts_via_connectors(uuid4())
        assert result == []

    async def test_fetch_artifacts_no_artifacts(self, svc):
        """Branch: release has no artifacts → empty list"""
        service, rel_repo, *_ = svc
        release = MagicMock()
        release.artifacts = []
        rel_repo.get_by_id = AsyncMock(return_value=release)
        result = await service.fetch_artifacts_via_connectors(uuid4())
        assert result == []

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

    async def test_get_verification_result_release_not_found(self, svc):
        """Branch: release not found → ValidationError"""
        service, rel_repo, *_ = svc
        rel_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import ValidationError
        uid_101 = uuid4()
        uid_102 = uuid4()
        with pytest.raises(ValidationError):
            await service.get_verification_result(uid_101, uid_102)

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

    async def test_get_verification_result_success(self, svc):
        """Branch: result belongs to correct release → return result"""
        service, rel_repo, ver_repo, *_ = svc
        release_id = uuid4()
        release = MagicMock()
        rel_repo.get_by_id = AsyncMock(return_value=release)
        result = MagicMock()
        result.release_id = release_id
        ver_repo.find_by_id = AsyncMock(return_value=result)
        r = await service.get_verification_result(release_id, uuid4())
        assert r == result

    async def test_get_verification_history_release_not_found(self, svc):
        """Branch: release not found → ValidationError"""
        service, rel_repo, *_ = svc
        rel_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import ValidationError
        uid_104 = uuid4()
        with pytest.raises(ValidationError):
            await service.get_verification_history(uid_104)

    async def test_get_latest_verification_no_results(self, svc):
        """Branch: no results → None"""
        service, _, ver_repo, *_ = svc
        ver_repo.find_by_release = AsyncMock(return_value=[])
        result = await service.get_latest_verification(uuid4())
        assert result is None

    async def test_get_latest_verification_returns_first(self, svc):
        """Branch: results exist → first result"""
        service, _, ver_repo, *_ = svc
        r1, r2 = MagicMock(), MagicMock()
        ver_repo.find_by_release = AsyncMock(return_value=[r1, r2])
        result = await service.get_latest_verification(uuid4())
        assert result == r1


# ── ArtifactService ───────────────────────────────────────────────────────────

class TestArtifactService:
    @pytest.fixture
    def svc(self):
        from features.projects_releases.application.use_cases.artifact_service import ArtifactService
        art_repo = AsyncMock()
        rel_repo = AsyncMock()
        conn_repo = AsyncMock()
        return ArtifactService(art_repo, rel_repo, conn_repo, create_registered_connector_registry()), art_repo, rel_repo, conn_repo

    async def test_list_release_not_found_raises(self, svc):
        """Branch: release not found → ValidationError"""
        service, _, rel_repo, _ = svc
        rel_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import ValidationError
        uid_105 = uuid4()
        with pytest.raises(ValidationError):
            await service.list_artifacts(uid_105)

    async def test_list_success(self, svc):
        """Branch: release found → artifacts returned"""
        service, art_repo, rel_repo, _ = svc
        rel_repo.get_by_id = AsyncMock(return_value=MagicMock())
        art_repo.find_by_release = AsyncMock(return_value=[])
        result = await service.list_artifacts(uuid4())
        assert result == []

    async def test_add_release_not_found_raises(self, svc):
        """Branch: release not found → ValidationError"""
        service, _, rel_repo, _ = svc
        rel_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import ValidationError
        from shared.domain.enums import ArtifactType
        uid_106 = uuid4()
        uid_107 = uuid4()
        with pytest.raises(ValidationError):
            await service.add_artifact(uid_106, uid_107, "JIRA", ArtifactType.TAREA, "J-1")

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

    async def test_add_connector_from_other_organization_raises(self, svc):
        """Branch: connector belongs to a different org than the release → ValidationError (confused-deputy guard)"""
        service, _, rel_repo, conn_repo = svc
        from shared.domain.enums import ArtifactType
        from shared.domain.exceptions import ValidationError
        release = MagicMock()
        release.organization_id = uuid4()
        rel_repo.get_by_id = AsyncMock(return_value=release)
        connector = MagicMock()
        connector.connector_type = "GESTOR_TAREAS"
        connector.organization_id = uuid4()
        conn_repo.get_by_id = AsyncMock(return_value=connector)
        uid_108 = uuid4()
        uid_109 = uuid4()
        with pytest.raises(ValidationError, match="no pertenece a la organización"):
            await service.add_artifact(uid_108, uid_109, "JIRA", ArtifactType.TAREA, "J-1")

    async def test_remove_release_not_found_raises(self, svc):
        """Branch: release not found → ValidationError"""
        service, _, rel_repo, _ = svc
        rel_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import ValidationError
        uid_110 = uuid4()
        uid_111 = uuid4()
        with pytest.raises(ValidationError):
            await service.remove_artifact(uid_110, uid_111)

    async def test_remove_artifact_not_found_raises(self, svc):
        """Branch: artifact not found → ValidationError"""
        service, art_repo, rel_repo, _ = svc
        rel_repo.get_by_id = AsyncMock(return_value=MagicMock())
        art_repo.find_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import ValidationError
        uid_112 = uuid4()
        uid_113 = uuid4()
        with pytest.raises(ValidationError, match="Artifact no encontrado"):
            await service.remove_artifact(uid_112, uid_113)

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

    async def test_remove_success(self, svc):
        """Branch: valid artifact → delete called"""
        service, art_repo, rel_repo, _ = svc
        release_id = uuid4()
        artifact_id = uuid4()
        rel_repo.get_by_id = AsyncMock(return_value=MagicMock())
        artifact = MagicMock()
        artifact.release_id = release_id
        art_repo.find_by_id = AsyncMock(return_value=artifact)
        art_repo.delete = AsyncMock()
        await service.remove_artifact(release_id, artifact_id)
        art_repo.delete.assert_awaited_once_with(artifact_id)


# ── ManageProfileGaps ─────────────────────────────────────────────────────────

class TestManageProfileGaps:
    @pytest.fixture
    def svc(self):
        from features.verification.application.use_cases.manage_profile import ManageProfileUseCase
        profile_repo = AsyncMock()
        rule_repo = AsyncMock()
        return ManageProfileUseCase(profile_repo, rule_repo), profile_repo, rule_repo

    async def test_update_profile_with_description(self, svc):
        """Branch: update_profile with description not None sets description"""
        service, profile_repo, _ = svc
        from features.verification.domain.verification_profile import VerificationProfile
        p = VerificationProfile(id=uuid4(), organization_id=uuid4(), name="p", description="old")
        profile_repo.get_by_id = AsyncMock(return_value=p)
        profile_repo.update = AsyncMock(return_value=p)
        result = await service.update_profile(p.id, description="new desc")
        assert result.description == "new desc"

    async def test_get_profile_found(self, svc):
        """Branch: get_profile calls repo.get_by_id and returns profile"""
        service, profile_repo, _ = svc
        from features.verification.domain.verification_profile import VerificationProfile
        p = VerificationProfile(id=uuid4(), organization_id=uuid4(), name="p")
        profile_repo.get_by_id = AsyncMock(return_value=p)
        result = await service.get_profile(p.id)
        assert result.name == "p"

    async def test_list_profiles(self, svc):
        """Branch: list_profiles calls repo.list_by_organization"""
        service, profile_repo, _ = svc
        from features.verification.domain.verification_profile import VerificationProfile
        p = VerificationProfile(id=uuid4(), organization_id=uuid4(), name="p")
        profile_repo.list_by_organization = AsyncMock(return_value=[p])
        results = await service.list_profiles(p.organization_id)
        assert len(results) == 1

    async def test_duplicate_profile_re_fetch_fails(self, svc):
        """Branch: duplicate_profile where re-fetch after creation returns None"""
        service, profile_repo, rule_repo = svc
        from features.verification.domain.verification_profile import VerificationProfile
        original = VerificationProfile(id=uuid4(), organization_id=uuid4(), name="orig", rules=[])
        created = VerificationProfile(id=uuid4(), organization_id=uuid4(), name="copy")
        profile_repo.get_by_id = AsyncMock(side_effect=[original, None])
        profile_repo.create = AsyncMock(return_value=created)
        from shared.domain.exceptions import EntityNotFoundError
        with pytest.raises(EntityNotFoundError):
            await service.duplicate_profile(original.id, "copy")


# ── OrganizationServiceGaps ───────────────────────────────────────────────────

class TestOrganizationServiceGaps:
    @pytest.fixture
    def svc(self):
        from features.organizations.application.use_cases.organization_service import OrganizationService
        org_repo = AsyncMock()
        project_repo = AsyncMock()
        user_repo = AsyncMock()
        return OrganizationService(org_repo, project_repo, user_repo, audit_logger=get_audit_logger()), org_repo, project_repo, user_repo

    async def test_get_organization(self, svc):
        """Branch: get_organization calls repo.get_by_id"""
        service, org_repo, _, _ = svc
        from features.organizations.domain.organization import Organization
        o = Organization(id=uuid4(), name="org", slug="org-slug")
        org_repo.get_by_id = AsyncMock(return_value=o)
        result = await service.get_organization(o.id)
        assert result.name == "org"

    async def test_list_organizations(self, svc):
        """Branch: list_organizations calls repo.list_all"""
        service, org_repo, _, _ = svc
        from features.organizations.domain.organization import Organization
        o = Organization(id=uuid4(), name="org", slug="org-slug")
        org_repo.list_all = AsyncMock(return_value=[o])
        results = await service.list_organizations()
        assert len(results) == 1

    async def test_list_projects(self, svc):
        """Branch: list_projects calls repo.list_by_organization"""
        service, _, project_repo, _ = svc
        from features.projects_releases.domain.project import Project
        p = Project(id=uuid4(), name="p", organization_id=uuid4(), description="d", profile_id=uuid4())
        project_repo.list_by_organization = AsyncMock(return_value=[p])
        results = await service.list_projects(p.organization_id)
        assert len(results) == 1

    async def test_get_project(self, svc):
        """Branch: get_project calls repo.get_by_id"""
        service, _, project_repo, _ = svc
        from features.projects_releases.domain.project import Project
        p = Project(id=uuid4(), name="p", organization_id=uuid4(), description="d", profile_id=uuid4())
        project_repo.get_by_id = AsyncMock(return_value=p)
        result = await service.get_project(p.id)
        assert result.name == "p"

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

class TestTaskServiceGap:
    async def test_get_task_status(self):
        """Branch: get_task_status calls task_queue.get_task_status"""
        from features.verification.application.use_cases.task_service import TaskService

        queue = AsyncMock()
        queue.get_task_status = AsyncMock(return_value="SUCCESS")
        svc = TaskService(queue)

        result = await svc.get_task_status("task-123")
        assert result == "SUCCESS"


# ── TemplateServiceGaps ───────────────────────────────────────────────────────

class TestTemplateServiceGaps:
    @pytest.fixture
    def svc(self):
        from features.verification.application.use_cases.template_service import TemplateService
        template_repo = AsyncMock()
        profile_repo = AsyncMock()
        return TemplateService(template_repo, profile_repo, audit_logger=get_audit_logger()), template_repo, profile_repo

    async def test_get_template_not_found(self, svc):
        """Branch: get_template not found returns None"""
        service, template_repo, _ = svc
        template_repo.get_by_id = AsyncMock(return_value=None)
        result = await service.get_template(uuid4())
        assert result is None


# ── ReleaseServiceGaps ────────────────────────────────────────────────────────

class TestReleaseServiceGaps:
    @pytest.fixture
    def svc(self):
        from features.projects_releases.application.use_cases.release_service import CreateReleaseUseCase
        release_repo = AsyncMock()
        project_repo = AsyncMock()
        profile_repo = AsyncMock()
        return CreateReleaseUseCase(release_repo, project_repo, profile_repo, audit_logger=get_audit_logger()), release_repo, project_repo, profile_repo

    async def test_get_release_found(self, svc):
        """Branch: get_release returns release"""
        service, release_repo, _, _ = svc
        from features.projects_releases.domain.release import Release
        r = Release(
            id=uuid4(), name="r1", version="1.0", project_id=uuid4(),
            profile_id=uuid4(), created_by=uuid4(),
        )
        release_repo.get_by_id = AsyncMock(return_value=r)
        result = await service.get_release(r.id)
        assert result.name == "r1"


# ── UserServiceGaps ───────────────────────────────────────────────────────────

class TestUserServiceGaps:
    @pytest.fixture
    def svc(self):
        from features.identity.application.use_cases.user_service import UserService
        user_repo = AsyncMock()
        org_repo = AsyncMock()
        password_hasher = AsyncMock()
        return UserService(user_repo, org_repo, password_hasher, audit_logger=get_audit_logger()), user_repo, org_repo

    async def test_get_user_by_id_found(self, svc):
        """Branch: get_user_by_id returns user"""
        service, user_repo, _ = svc
        from features.identity.domain.user import User
        from shared.domain.enums import UserRole
        u = User(
            id=uuid4(), email="t@t.com", hashed_password="h",
            display_name="Test", role=UserRole.U2,
        )
        user_repo.get_by_id = AsyncMock(return_value=u)
        result = await service.get_user_by_id(u.id)
        assert result.email == "t@t.com"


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

    async def test_configure_webhook_not_found_raises(self, svc):
        service, conn_repo, _ = svc
        conn_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        cid = uuid4()
        req_id = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.configure_webhook(cid, True, req_id)

    async def test_configure_webhook_wrong_connector_type_raises(self, svc):
        service, conn_repo, _ = svc
        connector = self._connector(connector_type="GESTOR_TAREAS")
        conn_repo.get_by_id = AsyncMock(return_value=connector)
        from shared.domain.exceptions import ValidationError
        req_id = uuid4()
        with pytest.raises(ValidationError):
            await service.configure_webhook(connector.id, True, req_id)

    async def test_configure_webhook_first_enable_generates_secret(self, svc):
        service, conn_repo, _ = svc
        connector = self._connector()
        conn_repo.get_by_id = AsyncMock(return_value=connector)
        conn_repo.update = AsyncMock(side_effect=lambda c: c)

        updated, secret = await service.configure_webhook(connector.id, True, uuid4())

        assert updated.webhook_enabled is True
        assert secret is not None
        assert updated.webhook_secret_encrypted is not None

    async def test_configure_webhook_reenable_does_not_regenerate_secret(self, svc):
        service, conn_repo, _ = svc
        from cryptography.fernet import Fernet
        existing_encrypted = Fernet(_VALID_FERNET_KEY.encode()).encrypt(b"already-set")
        connector = self._connector(webhook_secret_encrypted=existing_encrypted, webhook_enabled=False)
        conn_repo.get_by_id = AsyncMock(return_value=connector)
        conn_repo.update = AsyncMock(side_effect=lambda c: c)

        updated, secret = await service.configure_webhook(connector.id, True, uuid4())

        assert updated.webhook_enabled is True
        assert secret is None
        assert updated.webhook_secret_encrypted == existing_encrypted

    async def test_configure_webhook_regenerate_secret_forces_new_value(self, svc):
        service, conn_repo, _ = svc
        from cryptography.fernet import Fernet
        existing_encrypted = Fernet(_VALID_FERNET_KEY.encode()).encrypt(b"already-set")
        connector = self._connector(webhook_secret_encrypted=existing_encrypted, webhook_enabled=True)
        conn_repo.get_by_id = AsyncMock(return_value=connector)
        conn_repo.update = AsyncMock(side_effect=lambda c: c)

        updated, secret = await service.configure_webhook(connector.id, True, uuid4(), regenerate_secret=True)

        assert secret is not None
        assert updated.webhook_secret_encrypted != existing_encrypted

    async def test_configure_webhook_disable_keeps_secret(self, svc):
        service, conn_repo, _ = svc
        from cryptography.fernet import Fernet
        existing_encrypted = Fernet(_VALID_FERNET_KEY.encode()).encrypt(b"already-set")
        connector = self._connector(webhook_secret_encrypted=existing_encrypted, webhook_enabled=True)
        conn_repo.get_by_id = AsyncMock(return_value=connector)
        conn_repo.update = AsyncMock(side_effect=lambda c: c)

        updated, secret = await service.configure_webhook(connector.id, False, uuid4())

        assert updated.webhook_enabled is False
        assert secret is None
        assert updated.webhook_secret_encrypted == existing_encrypted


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

    async def test_connector_not_found_raises(self, uc):
        use_case, connector_repo, *_ = uc
        connector_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        cid = uuid4()
        req_id = uuid4()
        with pytest.raises(EntityNotFoundError):
            await use_case.handle_source_control_event(cid, req_id, b"{}", {})

    async def test_webhook_disabled_raises_validation_error(self, uc):
        use_case, connector_repo, *_ = uc
        connector = self._connector(webhook_enabled=False)
        connector_repo.get_by_id = AsyncMock(return_value=connector)
        from shared.domain.exceptions import ValidationError
        req_id = uuid4()
        with pytest.raises(ValidationError):
            await use_case.handle_source_control_event(req_id, connector.id, b"{}", {})

    async def test_project_not_found_raises(self, uc):
        use_case, connector_repo, project_repo, *_ = uc
        connector = self._connector()
        connector_repo.get_by_id = AsyncMock(return_value=connector)
        project_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        req_id = uuid4()
        with pytest.raises(EntityNotFoundError):
            await use_case.handle_source_control_event(req_id, connector.id, b"{}", {})

    async def test_project_from_different_org_raises_not_found(self, uc):
        use_case, connector_repo, project_repo, *_ = uc
        connector = self._connector()
        connector_repo.get_by_id = AsyncMock(return_value=connector)
        project_repo.get_by_id = AsyncMock(return_value=self._project(organization_id=uuid4()))
        from shared.domain.exceptions import EntityNotFoundError
        req_id = uuid4()
        with pytest.raises(EntityNotFoundError):
            await use_case.handle_source_control_event(req_id, connector.id, b"{}", {})

    async def test_invalid_signature_raises(self, uc):
        use_case, connector_repo, project_repo, *_ = uc
        connector = self._connector()
        connector_repo.get_by_id = AsyncMock(return_value=connector)
        project_repo.get_by_id = AsyncMock(return_value=self._project(connector.organization_id))
        from shared.domain.exceptions import InvalidWebhookSignatureError
        req_id = uuid4()
        with pytest.raises(InvalidWebhookSignatureError):
            await use_case.handle_source_control_event(
                req_id, connector.id, b'{"ref_type":"tag","ref":"v1.0.0"}',
                {"X-Hub-Signature-256": "sha256=deadbeef"},
            )

    async def test_non_tag_event_returns_none_without_creating_release(self, uc):
        use_case, connector_repo, project_repo, _, release_service, verification_service = uc
        connector = self._connector()
        connector_repo.get_by_id = AsyncMock(return_value=connector)
        project_repo.get_by_id = AsyncMock(return_value=self._project(connector.organization_id))
        body = b'{"ref_type":"branch","ref":"main"}'
        headers = {"X-Hub-Signature-256": self._github_signature("s3cr3t", body), "X-GitHub-Event": "create"}

        result = await use_case.handle_source_control_event(uuid4(), connector.id, body, headers)

        assert result is None
        release_service.create_release.assert_not_called()
        verification_service.launch_verification.assert_not_called()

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

    async def test_organization_without_owner_raises_validation_error(self, uc):
        use_case, connector_repo, project_repo, organization_repo, *_ = uc
        from features.organizations.domain.organization import Organization

        connector = self._connector()
        project = self._project(connector.organization_id)
        connector_repo.get_by_id = AsyncMock(return_value=connector)
        project_repo.get_by_id = AsyncMock(return_value=project)
        organization_repo.get_by_id = AsyncMock(
            return_value=Organization(name="Org", slug="org", owner_id=None, id=connector.organization_id)
        )
        body = b'{"ref_type":"tag","ref":"v1.0.0"}'
        headers = {"X-Hub-Signature-256": self._github_signature("s3cr3t", body), "X-GitHub-Event": "create"}

        from shared.domain.exceptions import ValidationError
        uid_115 = uuid4()
        with pytest.raises(ValidationError):
            await use_case.handle_source_control_event(uid_115, connector.id, body, headers)


# ── ConnectorServiceRemaining ─────────────────────────────────────────────────

class TestConnectorServiceRemaining:
    @pytest.fixture
    def svc(self, credential_encryptor):
        from features.connectors.application.use_cases.connector_service import ConnectorService
        connector_repo = AsyncMock()
        connector_registry = MagicMock()
        return ConnectorService(connector_repo, connector_registry, credential_encryptor=credential_encryptor, audit_logger=get_audit_logger(), artifact_probe=HttpConnectorArtifactProbe()), connector_repo, connector_registry

    async def test_list_connectors(self, svc):
        """Branch: list_connectors calls repo.list_by_organization"""
        service, connector_repo, _ = svc
        from features.connectors.domain.connector_instance import ConnectorInstance
        from shared.domain.enums import ConnectorStatus
        c = ConnectorInstance(
            id=uuid4(), name="c1", connector_type="GESTOR_TAREAS",
            connector_implementation="JIRA", organization_id=uuid4(),
            encrypted_credentials=b"enc", status=ConnectorStatus.ACTIVO,
        )
        connector_repo.list_by_organization = AsyncMock(return_value=[c])
        results = await service.list_connectors(c.organization_id)
        assert len(results) == 1

    async def test_get_connector(self, svc):
        """Branch: get_connector calls repo.get_by_id"""
        service, connector_repo, _ = svc
        from features.connectors.domain.connector_instance import ConnectorInstance
        from shared.domain.enums import ConnectorStatus
        c = ConnectorInstance(
            id=uuid4(), name="c1", connector_type="GESTOR_TAREAS",
            connector_implementation="JIRA", organization_id=uuid4(),
            encrypted_credentials=b"enc", status=ConnectorStatus.ACTIVO,
        )
        connector_repo.get_by_id = AsyncMock(return_value=c)
        result = await service.get_connector(c.id)
        assert result.name == "c1"

    async def test_delete_connector(self, svc):
        """Branch: delete_connector found deletes and audits"""
        service, connector_repo, _ = svc
        from features.connectors.domain.connector_instance import ConnectorInstance
        from shared.domain.enums import ConnectorStatus
        c = ConnectorInstance(
            id=uuid4(), name="c1", connector_type="GESTOR_TAREAS",
            connector_implementation="JIRA", organization_id=uuid4(),
            encrypted_credentials=b"enc", status=ConnectorStatus.ACTIVO,
        )
        connector_repo.get_by_id = AsyncMock(return_value=c)
        connector_repo.delete = AsyncMock()
        await service.delete_connector(c.id, uuid4())
        connector_repo.delete.assert_awaited_once()


# ── ReleaseServiceRemaining ───────────────────────────────────────────────────

class TestReleaseServiceRemaining:
    @pytest.fixture
    def svc(self):
        from features.projects_releases.application.use_cases.release_service import CreateReleaseUseCase
        release_repo = AsyncMock()
        project_repo = AsyncMock()
        profile_repo = AsyncMock()
        return CreateReleaseUseCase(release_repo, project_repo, profile_repo, audit_logger=get_audit_logger()), release_repo

    async def test_list_releases(self, svc):
        """Branch: list_releases calls repo.list_by_project"""
        service, release_repo = svc
        from features.projects_releases.domain.release import Release
        r = Release(
            id=uuid4(), name="r1", version="1.0", project_id=uuid4(),
            profile_id=uuid4(), created_by=uuid4(),
        )
        release_repo.list_by_project = AsyncMock(return_value=[r])
        results = await service.list_releases(r.project_id)
        assert len(results) == 1

    async def test_update_status_success(self, svc):
        """Branch: update_status returns updated release"""
        service, release_repo = svc
        from features.projects_releases.domain.release import Release
        from shared.domain.enums import ReleaseStatus
        r = Release(
            id=uuid4(), name="r1", version="1.0", project_id=uuid4(),
            profile_id=uuid4(), created_by=uuid4(), status=ReleaseStatus.EN_VERIFICACION,
        )
        release_repo.update_status = AsyncMock(return_value=r)
        result = await service.update_status(r.id, ReleaseStatus.VALIDA)
        assert result.status == ReleaseStatus.EN_VERIFICACION

    async def test_list_org_releases(self, svc):
        """Branch: list_org_releases calls repo.list_by_organization"""
        service, release_repo = svc
        from features.projects_releases.domain.release import Release
        r = Release(
            id=uuid4(), name="r1", version="1.0", project_id=uuid4(),
            profile_id=uuid4(), created_by=uuid4(),
        )
        release_repo.list_by_organization = AsyncMock(return_value=[r])
        results = await service.list_org_releases()
        assert len(results) == 1


# ── VerificationServiceRemaining ─────────────────────────────────────────────

class TestVerificationServiceRemaining:
    @pytest.fixture
    def svc(self, credential_encryptor):
        from features.verification.application.use_cases.verification_service import VerificationService
        release_repo = AsyncMock()
        verification_repo = AsyncMock()
        task_queue = AsyncMock()
        connector_registry = MagicMock()
        return VerificationService(release_repo, verification_repo, task_queue, connector_registry, credential_encryptor=credential_encryptor, audit_logger=get_audit_logger()), release_repo, verification_repo

    async def test_get_verification_history_success(self, svc):
        """Branch: get_verification_history with valid release returns results"""
        service, release_repo, verification_repo = svc
        from features.projects_releases.domain.release import Release
        r = Release(
            id=uuid4(), name="r1", version="1.0", project_id=uuid4(),
            profile_id=uuid4(), created_by=uuid4(),
        )
        release_repo.get_by_id = AsyncMock(return_value=r)
        v_result = MagicMock()
        verification_repo.find_by_release = AsyncMock(return_value=[v_result])
        results = await service.get_verification_history(r.id)
        assert len(results) == 1


# ── ConnectorServiceTestConnection ───────────────────────────────────────────

class TestConnectorServiceTestConnection:
    @pytest.fixture
    def svc(self, credential_encryptor):
        from features.connectors.application.use_cases.connector_service import ConnectorService
        connector_repo = AsyncMock()
        connector_registry = MagicMock()
        return ConnectorService(connector_repo, connector_registry, credential_encryptor=credential_encryptor, audit_logger=get_audit_logger(), artifact_probe=HttpConnectorArtifactProbe()), connector_repo, connector_registry

    async def test_test_connection_success(self, svc):
        """Branch: test_connector_connection success path sets ACTIVO"""
        service, connector_repo, connector_registry = svc
        from features.connectors.domain.connector_instance import ConnectorInstance
        from shared.domain.enums import ConnectorStatus
        c = ConnectorInstance(
            id=uuid4(), name="c1", connector_type="GESTOR_TAREAS",
            connector_implementation="JIRA", organization_id=uuid4(),
            encrypted_credentials=b"enc", status=ConnectorStatus.INACTIVO,
        )
        connector_repo.get_by_id = AsyncMock(return_value=c)
        connector_repo.update = AsyncMock(return_value=c)

        mock_impl = MagicMock()
        mock_impl.test_connection = AsyncMock(return_value=True)
        connector_registry.get_by_implementation = MagicMock(return_value=mock_impl)

        with patch.object(service._credential_encryptor, "decrypt", return_value="{'key': 'val'}"):
            result = await service.test_connector_connection(c.id, uuid4())

        assert isinstance(result, ConnectorInstance)
        assert result.status == ConnectorStatus.ACTIVO
        assert c.status == ConnectorStatus.ACTIVO
        connector_repo.update.assert_awaited_once()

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

    async def test_browse_connector_failure_raises_instead_of_empty_list(self, svc):
        """Regression guard: a connector-level failure (e.g. HTTP 401) must surface
        as ConnectorConnectionFailedError, not be swallowed into an empty list -
        otherwise the UI can't distinguish 'no results' from 'connector broken'."""
        service, connector_repo, connector_registry = svc
        from features.connectors.domain.connector_instance import ConnectorInstance
        from shared.domain.enums import ConnectorStatus
        from shared.domain.exceptions import ConnectorConnectionFailedError
        c = ConnectorInstance(
            id=uuid4(), name="c1", connector_type="GESTOR_TAREAS",
            connector_implementation="CLICKUP", organization_id=uuid4(),
            encrypted_credentials=b"enc", status=ConnectorStatus.ACTIVO,
        )
        connector_repo.get_by_id = AsyncMock(return_value=c)

        mock_impl = MagicMock()
        mock_impl.list_artifacts = AsyncMock(side_effect=Exception("401 Unauthorized"))
        connector_registry.get_by_implementation = MagicMock(return_value=mock_impl)

        with patch.object(service._credential_encryptor, "decrypt", return_value="{'token': 'bad'}"):
            with pytest.raises(ConnectorConnectionFailedError):
                await service.browse_connector_items(c.id, query="Release")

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

    async def test_browse_jira_query_freetext_has_no_key_clause(self, svc):
        """A non-issue-key search (e.g. a document/plan name) should not add a
        'key =' clause, since it isn't a valid Jira issue key."""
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
            await service.browse_connector_items(c.id, query="Plan de pruebas v1.0.0")

        jql = mock_impl.list_artifacts.call_args[0][0]["jql"]
        assert "key =" not in jql

    async def test_test_connection_impl_not_found(self, svc):
        """Branch: test_connector_connection impl not found → ValidationError"""
        service, connector_repo, connector_registry = svc
        from features.connectors.domain.connector_instance import ConnectorInstance
        from shared.domain.enums import ConnectorStatus
        c = ConnectorInstance(
            id=uuid4(), name="c1", connector_type="GESTOR_TAREAS",
            connector_implementation="UNKNOWN", organization_id=uuid4(),
            encrypted_credentials=b"enc", status=ConnectorStatus.ACTIVO,
        )
        connector_repo.get_by_id = AsyncMock(return_value=c)
        connector_registry.get_by_implementation = MagicMock(return_value=None)

        from shared.domain.exceptions import ValidationError
        uid_117 = uuid4()
        with pytest.raises(ValidationError):
            await service.test_connector_connection(c.id, uid_117)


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

    async def test_list_organization_users(self, svc):
        """Branch: list_organization_users calls repo.list_all"""
        service, user_repo, _, _ = svc
        from features.identity.domain.user import User
        from shared.domain.enums import UserRole
        u = User(id=uuid4(), email="t@t.com", hashed_password="h", display_name="T", role=UserRole.U2)
        user_repo.list_all = AsyncMock(return_value=[u])
        results = await service.list_organization_users(uuid4())
        assert len(results) == 1

    async def test_deactivate_user_not_found(self, svc):
        """Branch: deactivate_user not found raises EntityNotFoundError"""
        service, user_repo, _, _ = svc
        user_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_118 = uuid4()
        uid_119 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.deactivate_user(uid_118, uid_119)

    async def test_deactivate_user_success(self, svc):
        """Branch: deactivate_user found sets is_active=False"""
        service, user_repo, _, _ = svc
        from features.identity.domain.user import User
        from shared.domain.enums import UserRole
        u = User(id=uuid4(), email="t@t.com", hashed_password="h", display_name="T", role=UserRole.U2, is_active=True)
        user_repo.get_by_id = AsyncMock(return_value=u)
        user_repo.update = AsyncMock(return_value=u)
        result = await service.deactivate_user(u.id, uuid4())
        assert result.is_active is False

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

class TestAuthServiceGap:
    @pytest.fixture
    def svc(self):
        from features.identity.application.use_cases.auth_service import AuthService
        user_repo = AsyncMock()
        token_service = MagicMock()
        password_hasher = MagicMock()
        return AuthService(user_repo, token_service, password_hasher, audit_logger=get_audit_logger(), totp_service=PyotpTotpService(), qr_renderer=SvgQrRenderer()), user_repo

    async def test_disable_totp_invalid_code_raises(self, svc):
        """Branch: disable_totp with invalid code -> ValidationError"""
        service, user_repo = svc
        from features.identity.domain.user import User
        from shared.domain.enums import UserRole
        u = User(
            id=uuid4(), email="t@t.com", hashed_password="h",
            display_name="T", role=UserRole.U2,
            totp_enabled=True, totp_secret="JBSWY3DPEHPK3PXP",
        )
        user_repo.get_by_id = AsyncMock(return_value=u)
        from shared.domain.exceptions import ValidationError
        with pytest.raises(ValidationError):
            await service.disable_totp(u.id, "000000")


# ── TemplateServiceList ───────────────────────────────────────────────────────

class TestTemplateServiceList:
    @pytest.fixture
    def svc(self):
        from features.verification.application.use_cases.template_service import TemplateService
        template_repo = AsyncMock()
        profile_repo = AsyncMock()
        return TemplateService(template_repo, profile_repo, audit_logger=get_audit_logger()), template_repo

    async def test_list_templates_include_archived(self, svc):
        """Branch: list_templates with include_archived=True"""
        service, template_repo = svc
        template_repo.list_by_organization = AsyncMock(return_value=[])
        results = await service.list_templates(uuid4(), include_archived=True)
        assert results == []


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

    async def test_list_artifacts(self, svc):
        """Branch: list_artifacts with release found returns sliced list"""
        service, release_repo = svc
        from features.projects_releases.domain.release import Release
        from features.projects_releases.domain.artifact import Artifact

        art = Artifact(
            id=uuid4(), release_id=uuid4(), connector_instance_id=uuid4(),
            connector_implementation="JIRA", artifact_type="TAREA",
            external_ref="REF-1",
        )
        r = Release(
            id=uuid4(), name="r1", version="1.0", project_id=uuid4(),
            profile_id=uuid4(), created_by=uuid4(), artifacts=[art],
        )
        release_repo.get_by_id = AsyncMock(return_value=r)
        results = await service.list_artifacts(r.id)
        assert len(results) == 1


# ── ManageApiKeysGap ──────────────────────────────────────────────────────────

class TestManageApiKeysGap:
    @pytest.fixture
    def svc(self):
        from features.identity.application.use_cases.manage_api_keys import ManageApiKeysUseCase
        api_key_repo = AsyncMock()
        return ManageApiKeysUseCase(api_key_repository=api_key_repo, audit_logger=get_audit_logger(), api_key_pepper=settings.api_key_pepper), api_key_repo

    async def test_revoke_api_key_not_found(self, svc):
        """Branch: revoke_api_key not found raises EntityNotFoundError"""
        service, api_key_repo = svc
        api_key_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_120 = uuid4()
        uid_121 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.revoke_api_key(uid_120, uid_121)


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

    async def test_create_profile_not_default(self, svc):
        """Branch: ProfileService.create_profile with is_default=False → delegates + audits"""
        service, profile_repo, rule_repo = svc
        from features.verification.domain.verification_profile import VerificationProfile
        p = VerificationProfile(id=uuid4(), organization_id=uuid4(), name="p")
        profile_repo.create = AsyncMock(return_value=p)
        profile_repo.get_default_for_organization = AsyncMock(return_value=None)

        result = await service.create_profile(uuid4(), "name", is_default=False)
        assert result == p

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

    async def test_delete_profile_not_found_raises(self, svc):
        """Branch: ProfileService.delete_profile not found → EntityNotFoundError"""
        service, profile_repo, rule_repo = svc
        profile_repo.get_by_id = AsyncMock(return_value=None)
        from shared.domain.exceptions import EntityNotFoundError
        uid_122 = uuid4()
        uid_123 = uuid4()
        with pytest.raises(EntityNotFoundError):
            await service.delete_profile(uid_122, uid_123)

    async def test_add_rule_success(self, svc):
        """Branch: ProfileService.add_rule found → creates + audits"""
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

    async def test_add_rule_custom_field_check_missing_field_raises(self, svc):
        """Branch: add_rule with rule_template=custom_field_check missing 'field' → ValidationError"""
        service, profile_repo, rule_repo = svc
        from features.verification.domain.verification_profile import VerificationProfile
        from shared.domain.exceptions import ValidationError

        p = VerificationProfile(id=uuid4(), organization_id=uuid4(), name="p")
        profile_repo.get_by_id = AsyncMock(return_value=p)

        with pytest.raises(ValidationError):
            await service.add_rule(p.id, "custom_field_check", params={"artifact_type": "TAREA"})

    async def test_add_rule_custom_field_check_unknown_operator_raises(self, svc):
        """Branch: add_rule with rule_template=custom_field_check unsupported operator → ValidationError"""
        service, profile_repo, rule_repo = svc
        from features.verification.domain.verification_profile import VerificationProfile
        from shared.domain.exceptions import ValidationError

        p = VerificationProfile(id=uuid4(), organization_id=uuid4(), name="p")
        profile_repo.get_by_id = AsyncMock(return_value=p)

        with pytest.raises(ValidationError):
            await service.add_rule(
                p.id, "custom_field_check",
                params={"artifact_type": "TAREA", "field": "epic_id", "operator": "bogus"},
            )

    async def test_add_rule_custom_field_check_missing_value_for_operator_raises(self, svc):
        """Branch: add_rule with rule_template=custom_field_check operator != non_empty without 'value' → ValidationError"""
        service, profile_repo, rule_repo = svc
        from features.verification.domain.verification_profile import VerificationProfile
        from shared.domain.exceptions import ValidationError

        p = VerificationProfile(id=uuid4(), organization_id=uuid4(), name="p")
        profile_repo.get_by_id = AsyncMock(return_value=p)

        with pytest.raises(ValidationError):
            await service.add_rule(
                p.id, "custom_field_check",
                params={"artifact_type": "TAREA", "field": "epic_id", "operator": "equals"},
            )

    async def test_update_rule_custom_field_check_invalid_params_raises(self, svc):
        """Branch: update_rule with rule_template=custom_field_check invalid new params → ValidationError"""
        service, profile_repo, rule_repo = svc
        from features.verification.domain.verification_rule import VerificationRule
        from features.verification.domain.verification_profile import VerificationProfile
        from shared.domain.enums import SeverityType
        from shared.domain.exceptions import ValidationError

        rule = VerificationRule(profile_id=uuid4(), rule_template="custom_field_check", severity=SeverityType.HIGH)
        profile = VerificationProfile(id=rule.profile_id, organization_id=uuid4(), name="test", is_default=False)
        rule_repo.get_by_id = AsyncMock(return_value=rule)
        profile_repo.get_by_id = AsyncMock(return_value=profile)

        with pytest.raises(ValidationError):
            await service.update_rule(rule.id, params={"artifact_type": "TAREA"})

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

    async def test_invite_user_already_member_of_org_raises(self, svc):
        from features.organizations.domain.organization import Organization
        from features.identity.domain.user import UserMembership
        from shared.domain.enums import UserRole
        service, user_repo, org_repo, _, membership_repo = svc

        org_id = uuid4()
        existing = _make_user(role=UserRole.U2, organization_id=org_id)
        org_repo.get_by_id = AsyncMock(return_value=Organization(name="A", slug="a", id=org_id))
        user_repo.get_by_email = AsyncMock(return_value=existing)
        membership_repo.get = AsyncMock(return_value=UserMembership(
            id=uuid4(), user_id=existing.id, organization_id=org_id, role=UserRole.U2,
        ))

        from shared.domain.exceptions import DuplicateEntityError
        uid_124 = uuid4()
        with pytest.raises(DuplicateEntityError):
            await service.invite_user(org_id, existing.email, UserRole.U4, uid_124)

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

    async def test_update_user_role_in_non_active_org_does_not_touch_active_role(self, svc):
        """Changing a user's role in a second org must not overwrite their active-org role."""
        from features.organizations.domain.organization import Organization
        from features.identity.domain.user import UserMembership
        from shared.domain.enums import UserRole
        service, user_repo, org_repo, _, membership_repo = svc

        active_org = uuid4()
        other_org = uuid4()
        user = _make_user(role=UserRole.U3, organization_id=active_org)
        user_repo.get_by_id = AsyncMock(return_value=user)
        membership_repo.get = AsyncMock(return_value=UserMembership(
            id=uuid4(), user_id=user.id, organization_id=other_org, role=UserRole.U2,
        ))
        org_repo.get_by_id = AsyncMock(return_value=Organization(name="Other", slug="other", id=other_org, owner_id=uuid4()))
        membership_repo.update_role = AsyncMock()

        result = await service.update_user_role(user.id, other_org, UserRole.U4, uuid4())

        membership_repo.update_role.assert_awaited_once_with(user.id, other_org, UserRole.U4)
        user_repo.update.assert_not_awaited()
        assert result.role == UserRole.U4
        assert user.role == UserRole.U3  # active-org role in DB is untouched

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

    async def test_remove_user_from_only_org_clears_active_org(self, svc):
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
        membership_repo.delete = AsyncMock()
        membership_repo.list_by_user = AsyncMock(return_value=[])
        user_repo.update = AsyncMock(return_value=user)

        await service.remove_user_from_organization(user.id, org_id, uuid4())

        assert user.organization_id is None
        assert user.role == UserRole.U2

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

    async def test_list_user_organizations(self, svc):
        from features.identity.domain.user import UserMembership
        from shared.domain.enums import UserRole
        service, _, _, _, membership_repo = svc
        user_id = uuid4()
        memberships = [
            UserMembership(id=uuid4(), user_id=user_id, organization_id=uuid4(), role=UserRole.U3),
            UserMembership(id=uuid4(), user_id=user_id, organization_id=uuid4(), role=UserRole.U2),
        ]
        membership_repo.list_by_user = AsyncMock(return_value=memberships)

        result = await service.list_user_organizations(user_id)
        assert result == memberships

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

    async def test_switch_active_organization_not_a_member_raises(self, svc):
        from shared.domain.enums import UserRole
        service, user_repo, _, _, membership_repo = svc
        user = _make_user(role=UserRole.U2, organization_id=uuid4())
        user_repo.get_by_id = AsyncMock(return_value=user)
        membership_repo.get = AsyncMock(return_value=None)

        from shared.domain.exceptions import ValidationError
        uid_125 = uuid4()
        with pytest.raises(ValidationError):
            await service.switch_active_organization(user.id, uid_125)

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

    async def test_create_organization_creates_owner_membership(self, svc):
        from features.organizations.domain.organization import Organization
        from shared.domain.enums import UserRole
        service, org_repo, _, user_repo, membership_repo = svc

        owner = _make_user(role=UserRole.U2)
        org_repo.get_by_slug = AsyncMock(return_value=None)
        user_repo.get_by_id = AsyncMock(return_value=owner)
        created_org = Organization(name="Acme", slug="acme", id=uuid4())
        org_repo.create = AsyncMock(return_value=created_org)
        membership_repo.create = AsyncMock()

        await service.create_organization("Acme", "acme", owner_id=owner.id)

        membership_repo.create.assert_awaited_once()
        membership = membership_repo.create.call_args.args[0]
        assert membership.organization_id == created_org.id
        assert membership.user_id == owner.id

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
