"""
Unit tests for core/email.py
"""
import pytest
from unittest.mock import patch

pytestmark = pytest.mark.unit


class TestSendFeedbackEmail:
    """Tests for EmailService.send_feedback_email"""

    @pytest.fixture
    def email_service(self):
        import os
        os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
        os.environ.setdefault("ENVIRONMENT", "test")
        os.environ.setdefault("JWT_SECRET_KEY", "base-choice-test-secret-key-32-ch!")
        os.environ.setdefault("JWT_ALGORITHM", "HS256")
        os.environ.setdefault("JWT_EXPIRE_MINUTES", "60")
        os.environ.setdefault("ALLOWED_ORIGINS", "*")
        os.environ.setdefault("ENCRYPTION_KEY", "dMs9Bu4qV9bunZU511boUnNpC0jYXubAfB8a5VPynsE=")
        os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
        os.environ.setdefault("CELERY_BROKER_URL", "redis://localhost:6379/0")
        os.environ.setdefault("CELERY_RESULT_BACKEND", "redis://localhost:6379/0")
        os.environ.setdefault("ENGINE_URL", "http://localhost:8081")
        os.environ.setdefault("ENGINE_API_KEY", "test-key")
        os.environ.setdefault("ADMIN_EMAIL", "admin@test.local")
        os.environ.setdefault("ADMIN_PASSWORD", "admin-pass")

        from shared.infrastructure.smtp_mailer import EmailService
        return EmailService()

    @pytest.mark.asyncio
    async def test_send_feedback_email_smtp_failure(self, email_service):
        """Test feedback email handles SMTP failure"""
        feedback = {
            "name": "Test",
            "email": "test@test.com",
            "rating": 1,
            "comments": "Bad"
        }

        with patch("shared.infrastructure.smtp_mailer._send_smtp", side_effect=Exception("SMTP error")):
            with pytest.raises(Exception, match="SMTP error"):
                await email_service.send_feedback_email(feedback)


class TestSendActivationEmail:
    """Tests for EmailService.send_activation_email"""

    @pytest.fixture
    def email_service(self):
        import os
        os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
        os.environ.setdefault("ENVIRONMENT", "test")
        os.environ.setdefault("JWT_SECRET_KEY", "base-choice-test-secret-key-32-ch!")
        os.environ.setdefault("JWT_ALGORITHM", "HS256")
        os.environ.setdefault("JWT_EXPIRE_MINUTES", "60")
        os.environ.setdefault("ALLOWED_ORIGINS", "*")
        os.environ.setdefault("ENCRYPTION_KEY", "dMs9Bu4qV9bunZU511boUnNpC0jYXubAfB8a5VPynsE=")
        os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
        os.environ.setdefault("CELERY_BROKER_URL", "redis://localhost:6379/0")
        os.environ.setdefault("CELERY_RESULT_BACKEND", "redis://localhost:6379/0")
        os.environ.setdefault("ENGINE_URL", "http://localhost:8081")
        os.environ.setdefault("ENGINE_API_KEY", "test-key")
        os.environ.setdefault("ADMIN_EMAIL", "admin@test.local")
        os.environ.setdefault("ADMIN_PASSWORD", "admin-pass")

        from shared.infrastructure.smtp_mailer import EmailService
        return EmailService()

    @pytest.mark.asyncio
    async def test_send_activation_email_smtp_failure(self, email_service):
        """Test activation email handles SMTP failure"""
        with patch("shared.infrastructure.smtp_mailer._send_smtp", side_effect=Exception("Connection refused")):
            with pytest.raises(Exception, match="Connection refused"):
                await email_service.send_activation_email(
                    to_email="user@test.com",
                    to_name="Test User",
                    token="abc123"
                )


class TestSendVerificationResultEmail:
    """Tests for EmailService.send_verification_result_email"""

    @pytest.fixture
    def email_service(self):
        import os
        os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
        os.environ.setdefault("ENVIRONMENT", "test")
        os.environ.setdefault("JWT_SECRET_KEY", "base-choice-test-secret-key-32-ch!")
        os.environ.setdefault("JWT_ALGORITHM", "HS256")
        os.environ.setdefault("JWT_EXPIRE_MINUTES", "60")
        os.environ.setdefault("ALLOWED_ORIGINS", "*")
        os.environ.setdefault("ENCRYPTION_KEY", "dMs9Bu4qV9bunZU511boUnNpC0jYXubAfB8a5VPynsE=")
        os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
        os.environ.setdefault("CELERY_BROKER_URL", "redis://localhost:6379/0")
        os.environ.setdefault("CELERY_RESULT_BACKEND", "redis://localhost:6379/0")
        os.environ.setdefault("ENGINE_URL", "http://localhost:8081")
        os.environ.setdefault("ENGINE_API_KEY", "test-key")
        os.environ.setdefault("ADMIN_EMAIL", "admin@test.local")
        os.environ.setdefault("ADMIN_PASSWORD", "admin-pass")

        from shared.infrastructure.smtp_mailer import EmailService
        return EmailService()

    @pytest.mark.asyncio
    async def test_send_verification_result_smtp_failure_logs_error(self, email_service):
        """Test verification result email logs error on SMTP failure but does not raise"""
        with patch("shared.infrastructure.smtp_mailer._send_smtp", side_effect=Exception("SMTP error")):
            # Should not raise, just log
            await email_service.send_verification_result_email(
                to_email="user@test.com",
                to_name="Test User",
                release_name="release-1",
                verdict="VALID",
                release_id="rel-123"
            )


class TestSendPasswordResetEmail:
    """Tests for EmailService.send_password_reset_email"""

    @pytest.fixture
    def email_service(self):
        import os
        os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
        os.environ.setdefault("ENVIRONMENT", "test")
        os.environ.setdefault("JWT_SECRET_KEY", "base-choice-test-secret-key-32-ch!")
        os.environ.setdefault("JWT_ALGORITHM", "HS256")
        os.environ.setdefault("JWT_EXPIRE_MINUTES", "60")
        os.environ.setdefault("ALLOWED_ORIGINS", "*")
        os.environ.setdefault("ENCRYPTION_KEY", "dMs9Bu4qV9bunZU511boUnNpC0jYXubAfB8a5VPynsE=")
        os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
        os.environ.setdefault("CELERY_BROKER_URL", "redis://localhost:6379/0")
        os.environ.setdefault("CELERY_RESULT_BACKEND", "redis://localhost:6379/0")
        os.environ.setdefault("ENGINE_URL", "http://localhost:8081")
        os.environ.setdefault("ENGINE_API_KEY", "test-key")
        os.environ.setdefault("ADMIN_EMAIL", "admin@test.local")
        os.environ.setdefault("ADMIN_PASSWORD", "admin-pass")

        from shared.infrastructure.smtp_mailer import EmailService
        return EmailService()

    @pytest.mark.asyncio
    async def test_send_password_reset_smtp_failure(self, email_service):
        """Test password reset email raises on SMTP failure"""
        with patch("shared.infrastructure.smtp_mailer._send_smtp", side_effect=Exception("Connection refused")):
            with pytest.raises(Exception, match="Connection refused"):
                await email_service.send_password_reset_email(
                    to_email="user@test.com",
                    to_name="Test User",
                    token="reset-token"
                )
