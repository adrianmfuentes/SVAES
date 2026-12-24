"""
Consolidated unit tests for core modules: bootstrap, dependencies, middleware,
rate_limit, password_hasher, audit, credential_encryptor, pseudonymizer, get_async_session.
"""

import asyncio
import hashlib
import os
import sys
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from fastapi import HTTPException

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("JWT_SECRET_KEY", "base-choice-test-secret-key-32-ch!")
os.environ.setdefault("JWT_ALGORITHM", "HS256")
os.environ.setdefault("JWT_EXPIRE_MINUTES", "60")
os.environ.setdefault("ALLOWED_ORIGINS", "*")
os.environ.setdefault("ENCRYPTION_KEY", "dMs9Bu4qV9bunZU511boUnNpC0jYXubAfB8a5VPynsE=") # NOSONAR
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("CELERY_BROKER_URL", "redis://localhost:6379/0")
os.environ.setdefault("CELERY_RESULT_BACKEND", "redis://localhost:6379/0")
os.environ.setdefault("ENGINE_URL", "http://localhost:8081")
os.environ.setdefault("ENGINE_API_KEY", "test-key")
os.environ.setdefault("ADMIN_EMAIL", "admin@test.local")
os.environ.setdefault("ADMIN_PASSWORD", "admin-pass")

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "api", "src"))

pytestmark = pytest.mark.unit

VALID_FERNET_KEY = "g7vylajG0IOM0hvMbCNcVWN7G9l1oIF_pHFIj5uO5m8=" # NOSONAR


# ── seed_admin_user ───────────────────────────────────────────────────────


class TestSeedAdminUser:
    """Cover every branch inside seed_admin_user."""

    @pytest.fixture
    def settings(self):
        from shared.infrastructure.config import Settings
        return Settings.model_construct(
            admin_email="admin@test.local",
            admin_password="admin-pass",
        )

    async def test_existing_admin_no_org_id_skips_and_logs(self, settings):
        """Branch: admin already exists, org_id is None → skip seed"""
        from bootstrap.seed import seed_admin_user
        from shared.infrastructure.database.models.user_model import UserModel
        from shared.domain.enums import UserRole

        existing = UserModel(
            id=uuid4(),
            email=settings.admin_email,
            hashed_password="hashed",
            display_name="Admin",
            role=UserRole.U3.value,
            organization_id=None,
            is_active=True,
        )

        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(return_value=MagicMock(scalar_one_or_none=MagicMock(return_value=existing)))
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock()

        with patch("bootstrap.seed.AsyncSessionLocal", return_value=mock_session):
            await seed_admin_user(settings)

        mock_session.commit.assert_not_awaited()

    async def test_existing_admin_with_org_id_strips_it(self, settings):
        """Branch: admin exists but has organization_id → strip it"""
        from bootstrap.seed import seed_admin_user
        from shared.infrastructure.database.models.user_model import UserModel
        from shared.domain.enums import UserRole

        existing = UserModel(
            id=uuid4(),
            email=settings.admin_email,
            hashed_password="hashed",
            display_name="Admin",
            role=UserRole.U3.value,
            organization_id=uuid4(),
            is_active=True,
        )

        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(return_value=MagicMock(scalar_one_or_none=MagicMock(return_value=existing)))
        mock_session.commit = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock()

        with patch("bootstrap.seed.AsyncSessionLocal", return_value=mock_session):
            await seed_admin_user(settings)

        assert existing.organization_id is None
        mock_session.commit.assert_awaited_once()

    async def test_no_admin_creates_successfully(self, settings):
        """Branch: no existing admin, email free → seed new admin"""
        from bootstrap.seed import seed_admin_user

        call_count = 0
        async def side_effect(stmt):
            nonlocal call_count
            call_count += 1
            return MagicMock(scalar_one_or_none=MagicMock(return_value=None))

        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(side_effect=side_effect)
        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock()

        with patch("bootstrap.seed.AsyncSessionLocal", return_value=mock_session):
            await seed_admin_user(settings)

        mock_session.add.assert_called_once()
        mock_session.commit.assert_awaited_once()
        mock_session.refresh.assert_awaited_once()


# ── repository factories ──────────────────────────────────────────────────


class TestRepositoryFactories:
    """Cover repository factory functions."""

    def test_get_profile_repository(self):
        """Cover get_profile_repository → returns SqlProfileRepository"""
        from bootstrap.repositories import get_profile_repository
        from features.verification.infrastructure.persistence.profile_repository import SqlProfileRepository
        repo = get_profile_repository()
        assert isinstance(repo, SqlProfileRepository)

# ── service factories ─────────────────────────────────────────────────────


class TestServiceFactories:
    """Cover service factory functions that wire dependencies."""

    def test_get_template_service(self):
        """Cover get_template_service → returns TemplateService"""
        from bootstrap.containers.verification import get_template_service
        from features.verification.application.use_cases.template_service import TemplateService
        svc = get_template_service()
        assert isinstance(svc, TemplateService)

    def test_get_notification_service(self):
        """Cover get_notification_service → returns NotificationService"""
        from bootstrap.containers.notifications import get_notification_service
        from features.notifications.application.use_cases.notification_service import NotificationService
        svc = get_notification_service()
        assert isinstance(svc, NotificationService)

    def test_get_rules_service(self):
        """Cover get_rules_service → returns RulesService"""
        from bootstrap.containers.verification import get_rules_service
        from features.verification.application.use_cases.rules_service import RulesService
        svc = get_rules_service()
        assert isinstance(svc, RulesService)

    def test_get_export_service(self):
        """Cover get_export_service → returns ExportService"""
        from bootstrap.containers.reporting import get_export_service
        from features.reporting.application.use_cases.export_service import ExportService
        svc = get_export_service()
        assert isinstance(svc, ExportService)

    def test_get_verification_service(self):
        """Cover get_verification_service → returns VerificationService"""
        from bootstrap.containers.verification import get_verification_service
        from features.verification.application.use_cases.verification_service import VerificationService
        svc = get_verification_service()
        assert isinstance(svc, VerificationService)


# ── access guard dependencies ─────────────────────────────────────────────


class TestAccessGuards:
    """Cover access guard dependency error branches."""

    @pytest.fixture
    def cu_admin(self):
        from shared.infrastructure.http.authentication import CurrentUser
        from shared.domain.enums import UserRole
        return CurrentUser(user_id=uuid4(), role=UserRole.U3, email="admin@test.com")

    @pytest.fixture
    def cu_operator(self):
        from shared.infrastructure.http.authentication import CurrentUser
        from shared.domain.enums import UserRole
        org_id = uuid4()
        return CurrentUser(user_id=uuid4(), role=UserRole.U2, email="op@test.com", organization_id=org_id)

    async def test_require_org_access_wrong_owner_raises_403(self, cu_operator):
        """Branch: operator with wrong organization owner → 403"""
        from shared.infrastructure.http.authorization import require_org_access
        org = MagicMock()
        org.owner_id = uuid4()
        org_repo = AsyncMock()
        org_repo.get_by_id = AsyncMock(return_value=org)
        membership_repo = AsyncMock()
        membership_repo.get = AsyncMock(return_value=None)

        dep = require_org_access()
        org_id = uuid4()
        with pytest.raises(HTTPException) as exc:
            await dep(org_id=org_id, current_user=cu_operator, org_repo=org_repo, membership_repo=membership_repo)
        assert exc.value.status_code == 403

    def test_require_role_u4_required_u2_fails(self, cu_operator):
        """Branch: U2 user blocked from U4 endpoint → 403"""
        from shared.infrastructure.http.authorization import require_role
        from shared.domain.enums import UserRole
        dep = require_role(UserRole.U4)
        with pytest.raises(HTTPException) as exc:
            dep(current_user=cu_operator)
        assert exc.value.status_code == 403

    async def test_require_profile_access_not_found_404(self, cu_operator):
        """Branch: profile not found → 404"""
        from shared.infrastructure.http.authorization import require_profile_access
        profile_repo = AsyncMock()
        profile_repo.get_by_id = AsyncMock(return_value=None)

        dep = require_profile_access()
        profile_id = uuid4()
        with pytest.raises(HTTPException) as exc:
            await dep(profile_id=profile_id, current_user=cu_operator, profile_repo=profile_repo)
        assert exc.value.status_code == 404

    async def test_require_rule_access_not_found_404(self, cu_operator):
        """Branch: rule not found → 404"""
        from shared.infrastructure.http.authorization import require_rule_access
        rule_repo = AsyncMock()
        rule_repo.get_by_id = AsyncMock(return_value=None)

        dep = require_rule_access()
        rule_id = uuid4()
        with pytest.raises(HTTPException) as exc:
            await dep(rule_id=rule_id, current_user=cu_operator, rule_repo=rule_repo)
        assert exc.value.status_code == 404

    async def test_require_api_key_access_not_found_404(self, cu_operator):
        """Branch: API key not found → 404"""
        from shared.infrastructure.http.authorization import require_api_key_access
        api_key_repo = AsyncMock()
        api_key_repo.get_by_id = AsyncMock(return_value=None)

        dep = require_api_key_access()
        key_id = uuid4()
        with pytest.raises(HTTPException) as exc:
            await dep(key_id=key_id, current_user=cu_operator, api_key_repo=api_key_repo)
        assert exc.value.status_code == 404

    def test_get_current_user_id_invalid_token_401(self):
        """Branch: invalid JWT token → 401"""
        from bootstrap.containers.identity import get_jwt_handler
        from shared.infrastructure.http.authentication import get_current_user_id
        creds = MagicMock()
        creds.credentials = "bad-token"
        settings = MagicMock()
        settings.jwt_secret_key = os.environ["JWT_SECRET_KEY"]
        settings.jwt_algorithm = os.environ["JWT_ALGORITHM"]
        settings.jwt_expire_minutes = 60
        settings.redis_url = None
        with pytest.raises(HTTPException) as exc:
            get_current_user_id(credentials=creds, tokens=get_jwt_handler(settings))
        assert exc.value.status_code == 401

    def test_get_current_user_role_invalid_token_401(self):
        """Branch: invalid JWT token for role extraction → 401"""
        from bootstrap.containers.identity import get_jwt_handler
        from shared.infrastructure.http.authentication import get_current_user_role
        creds = MagicMock()
        creds.credentials = "bad-token"
        settings = MagicMock()
        settings.jwt_secret_key = os.environ["JWT_SECRET_KEY"]
        settings.jwt_algorithm = os.environ["JWT_ALGORITHM"]
        settings.jwt_expire_minutes = 60
        settings.redis_url = None
        with pytest.raises(HTTPException) as exc:
            get_current_user_role(credentials=creds, tokens=get_jwt_handler(settings))
        assert exc.value.status_code == 401


# ── rate limit middleware ─────────────────────────────────────────────────


class TestRateLimitMiddleware:
    """Verify rate_limit limiter instantiation and configuration."""

    def test_limiter_is_instantiated(self):
        """Branch: rate_limit limiter is a Limiter instance with client_ip"""
        from slowapi import Limiter
        from shared.infrastructure.rate_limit import client_ip
        from shared.infrastructure.rate_limit import limiter

        assert isinstance(limiter, Limiter)
        assert limiter._key_func is client_ip  # type: ignore[attr-defined]

# ── rate limit functions ──────────────────────────────────────────────────


# ── password_hasher.needs_rehash ──────────────────────────────────────────


# ── audit logger gap ──────────────────────────────────────────────────────


class TestAuditLoggerGap:
    """Cover AuditLogger.log with running asyncio loop."""

    def test_log_with_running_loop_dispatches(self):
        """Branch: log with running asyncio loop dispatches to task"""
        from shared.infrastructure.audit import AuditLogger, AuditEntry, AuditEvent

        logger = AuditLogger()
        entry = AuditEntry(
            event=AuditEvent.PROFILE_CREATED,
            user_id=uuid4(),
            organization_id=uuid4(),
            resource_type="profile",
            resource_id=uuid4(),
            details={},
        )
        async def _run():
            logger.log(entry)
        asyncio.run(_run())


# ── FernetCredentialEncryptor ─────────────────────────────────────────────


# ── pseudonymize ──────────────────────────────────────────────────────────


class TestPseudonymize:
    """Cover pseudonymize function for all input types and PII keys."""

    def test_list_of_dicts_each_processed(self):
        """Branch: input is list of dicts → each item pseudonymized"""
        from features.verification.application.pseudonymizer import pseudonymize
        data = [{"email": "a@b.com"}, {"email": "c@d.com"}]
        result = pseudonymize(data)
        assert result[0]["email"].startswith("sha256:")
        assert result[1]["email"].startswith("sha256:")

# ── get_async_session ─────────────────────────────────────────────────────


# ── webhook_signature ─────────────────────────────────────────────────────


class TestWebhookSignature:
    """Cover core/webhook_signature.py: per-provider HMAC/token verification."""

    def test_verify_webhook_signature_dispatch_per_provider(self):
        import hmac
        from features.connectors.domain.webhook_signature import verify_webhook_signature
        secret, body = "s3cr3t", b"payload"
        digest = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        assert verify_webhook_signature("GITHUB", secret, body, f"sha256={digest}") is True
        assert verify_webhook_signature("BITBUCKET", secret, body, f"sha256={digest}") is True
        assert verify_webhook_signature("GITEA", secret, body, digest) is True
        assert verify_webhook_signature("GITLAB", secret, body, secret) is True

# ── webhook_payload_parser ────────────────────────────────────────────────


class TestWebhookPayloadParser:
    """Cover application/use_cases/main/webhook_payload_parser.py."""

    def test_github_release_published_event_parsed(self):
        from features.connectors.application.use_cases.webhook_payload_parser import parse_github_event
        event = parse_github_event("release", {"action": "published", "release": {"tag_name": "v2.0.0"}})
        assert event is not None
        assert event.tag_name == "v2.0.0"

    def test_gitlab_tag_push_event_parsed(self):
        from features.connectors.application.use_cases.webhook_payload_parser import parse_gitlab_event
        event = parse_gitlab_event("Tag Push Hook", {"ref": "refs/tags/v1.0.0", "checkout_sha": "abc123"})
        assert event is not None
        assert event.tag_name == "v1.0.0"

    def test_gitea_create_tag_event_parsed(self):
        from features.connectors.application.use_cases.webhook_payload_parser import parse_gitea_event
        event = parse_gitea_event("create", {"ref_type": "tag", "ref": "v3.0.0"})
        assert event is not None
        assert event.tag_name == "v3.0.0"

    def test_bitbucket_tag_push_parsed(self):
        from features.connectors.application.use_cases.webhook_payload_parser import parse_bitbucket_event
        payload = {"push": {"changes": [{"new": {"type": "tag", "name": "v1.5.0"}}]}}
        event = parse_bitbucket_event("repo:push", payload)
        assert event is not None
        assert event.tag_name == "v1.5.0"
