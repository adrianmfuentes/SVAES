import hashlib
import logging
import secrets
from datetime import timedelta

from features.identity.application.ports.i_user_repository import IUserRepository
from shared.application.i_clock import IClock
from shared.application.i_mailer import IMailer


_log = logging.getLogger(__name__)


class RequestPasswordReset:
    """Envía el enlace de restablecimiento sin revelar si el email existe."""

    def __init__(self, users: IUserRepository, mailer: IMailer, clock: IClock):
        self._users = users
        self._mailer = mailer
        self._clock = clock

    async def execute(self, email: str) -> None:
        try:
            user = await self._users.get_by_email(email)
            if user and user.is_active:
                token = secrets.token_urlsafe(32)
                user.password_reset_token = token
                user.password_reset_token_expiry = self._clock.now() + timedelta(hours=1)
                await self._users.update(user)
                await self._mailer.send_password_reset_email(user.email, user.display_name or user.email, token)
        except Exception:
            email_hash = hashlib.sha256(email.encode()).hexdigest()[:16]
            _log.exception("Forgot-password error for hash=%s", email_hash)
