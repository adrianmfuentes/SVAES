"""
Unit tests for infrastructure/primary/middleware modules.
Covers: rate_limit limiter instantiation and configuration, JWT handler, password hasher.
"""

import os
import sys
import pytest
from uuid import uuid4

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("JWT_SECRET_KEY", "base-choice-test-secret-key-32-ch!")
os.environ.setdefault("JWT_ALGORITHM", "HS256")
os.environ.setdefault("JWT_EXPIRE_MINUTES", "60")
os.environ.setdefault("ALLOWED_ORIGINS", "*")
os.environ.setdefault("ENCRYPTION_KEY", "g7vylajG0IOM0hvMbCNcVWN7G9l1oIF_pHFIj5uO5m8=")

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "api", "src"))

pytestmark = pytest.mark.unit


# ── JWT Handler ───────────────────────────────────────────────────────────────

class TestJwtHandler:
    @pytest.fixture
    def handler(self):
        from features.identity.infrastructure.gateways.jwt_handler import JwtHandler
        return JwtHandler(
            secret=os.environ["JWT_SECRET_KEY"],
            algorithm=os.environ["JWT_ALGORITHM"],
            access_token_expire_minutes=60,
            refresh_token_expire_days=30,
            redis_url=None,
        )

    def test_create_and_decode_refresh_token(self, handler):
        """Branch: create refresh token → is_refresh_token=True"""
        from shared.domain.enums import UserRole
        token = handler.create_refresh_token(
            user_id=uuid4(), email="x@x.com", role=UserRole.U2, organization_id=uuid4()
        )
        assert handler.is_refresh_token(token) is True

    def test_create_totp_pending_token_and_verify(self, handler):
        """Branch: create and verify TOTP pending token"""
        user_id = uuid4()
        token = handler.create_totp_pending_token(user_id)
        result = handler.verify_totp_pending_token(token)
        assert str(result) == str(user_id)

    def test_blacklist_token(self, handler):
        """Branch: blacklist_token with no redis → no error"""
        handler.blacklist_token("some-token", 0)

# ── Password Hasher ───────────────────────────────────────────────────────────
