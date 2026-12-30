from datetime import datetime, timedelta, timezone

from features.identity.application.ports.i_totp_authenticator import ITotpAuthenticator
from features.identity.application.ports.i_user_repository import IUserRepository
from features.identity.application.ports.i_token_issuer import ITokenIssuer
from shared.domain.exceptions import ValidationError
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent
from features.identity.application.authentication.results import LoginResult
from features.identity.application.authentication.issue_tokens import issue_tokens
from features.identity.application.authentication.lockout import LOCKOUT_DURATION_MINUTES, MAX_LOGIN_ATTEMPTS


class VerifyTotpLogin:
    """Completa el inicio de sesión con el código 2FA."""

    def __init__(
        self,
        user_repository: IUserRepository,
        token_service: ITokenIssuer,
        *,
        audit_logger: IAuditLogger,
        totp_service: ITotpAuthenticator,
    ) -> None:
        self._user_repo = user_repository
        self._token_service = token_service
        self._audit_logger = audit_logger
        self._totp = totp_service

    async def execute(self, totp_token: str, code: str) -> LoginResult:

        user_id = self._token_service.verify_totp_pending_token(totp_token)
        if not user_id:
            raise ValidationError("Token 2FA inválido o expirado")

        user = await self._user_repo.get_by_id(user_id)
        if not user or not user.totp_enabled or not user.totp_secret:
            raise ValidationError("Autenticación 2FA fallida")

        now = datetime.now(timezone.utc)
        if user.locked_until and user.locked_until > now:
            remaining = (user.locked_until - now).seconds // 60
            raise ValidationError(f"Cuenta bloqueada. Intenta en {remaining} minutos.")

        if not self._totp.verify(user.totp_secret, code):
            user.failed_login_attempts = user.failed_login_attempts + 1
            if user.failed_login_attempts >= MAX_LOGIN_ATTEMPTS:
                user.locked_until = now + timedelta(minutes=LOCKOUT_DURATION_MINUTES)
                user.failed_login_attempts = 0
            await self._user_repo.update(user)
            self._audit_logger.log(AuditEntry(
                event=AuditEvent.LOGIN_FAILED,
                user_id=user.id,
                organization_id=user.organization_id,
                resource_type="user",
                resource_id=user.id,
                details={"reason": "invalid_totp_code"},
            ))
            raise ValidationError("Código 2FA inválido")

        if user.failed_login_attempts > 0 or user.locked_until is not None:
            user.failed_login_attempts = 0
            user.locked_until = None
            await self._user_repo.update(user)

        return issue_tokens(user, self._token_service, self._audit_logger)
