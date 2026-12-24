import asyncio
import logging
from datetime import datetime, timedelta, timezone

from features.identity.application.ports.i_user_repository import IUserRepository
from features.identity.application.ports.i_token_issuer import ITokenIssuer
from features.identity.application.ports.i_password_hasher import IPasswordHasher
from shared.domain.exceptions import ValidationError
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent
from features.identity.application.authentication.results import LoginResult
from features.identity.application.authentication.issue_tokens import issue_tokens
from features.identity.application.authentication.lockout import LOCKOUT_DURATION_MINUTES, MAX_LOGIN_ATTEMPTS


_log = logging.getLogger(__name__)


class AuthenticateUser:
    """Inicia sesión con email y contraseña, aplicando bloqueo y 2FA."""

    def __init__(
        self,
        user_repository: IUserRepository,
        token_service: ITokenIssuer,
        password_hasher: IPasswordHasher,
        *,
        audit_logger: IAuditLogger,
    ) -> None:
        self._user_repo = user_repository
        self._token_service = token_service
        self._password_hasher = password_hasher
        self._audit_logger = audit_logger

    async def execute(
        self,
        email: str,
        password: str,
    ) -> LoginResult:
        user = await self._user_repo.get_by_email(email)
        if not user:
            raise ValidationError("Credenciales inválidas")

        if not user.is_active:
            raise ValidationError("Usuario inactivo")

        now = datetime.now(timezone.utc)
        if user.locked_until and user.locked_until > now:
            remaining = (user.locked_until - now).seconds // 60
            raise ValidationError(f"Cuenta bloqueada. Intenta en {remaining} minutos.")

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
                details={"reason": "max_attempts_exceeded"},
            ))
            self._audit_logger.log(AuditEntry(
                event=AuditEvent.SECURITY_BREACH_DETECTED,
                user_id=user.id,
                organization_id=user.organization_id,
                resource_type="user",
                resource_id=user.id,
                details={
                    "reason": "account_lockout",
                    "lockout_duration_minutes": LOCKOUT_DURATION_MINUTES,
                    "alert": "GDPR Art.33 — review if personal data breach occurred",
                },
            ))
            _log.warning("SECURITY ALERT: account locked out after max failed attempts — user_id=%s", user.id)
            raise ValidationError(f"Demasiados intentos fallidos. Cuenta bloqueada por {LOCKOUT_DURATION_MINUTES} minutos.")

        password_ok = await asyncio.to_thread(
            self._password_hasher.verify_password, password, user.hashed_password
        )
        if not password_ok:
            user.failed_login_attempts = user.failed_login_attempts + 1
            await self._user_repo.update(user)
            self._audit_logger.log(AuditEntry(
                event=AuditEvent.LOGIN_FAILED,
                user_id=user.id,
                organization_id=user.organization_id,
                resource_type="user",
                resource_id=user.id,
                details={"reason": "invalid_password"},
            ))
            # Same generic message as the "user not found" branch above: the remaining-attempts
            # count used to be appended here, which made the login error inconsistent and also
            # leaked brute-force calibration info to an attacker.
            raise ValidationError("Credenciales inválidas")

        needs_update = user.failed_login_attempts > 0 or user.locked_until is not None
        if self._password_hasher.needs_rehash(user.hashed_password):
            user.hashed_password = await asyncio.to_thread(
                self._password_hasher.hash_password, password
            )
            needs_update = True
        if needs_update:
            user.failed_login_attempts = 0
            user.locked_until = None
            await self._user_repo.update(user)

        if user.totp_enabled:
            totp_token = self._token_service.create_totp_pending_token(user.id)
            return LoginResult(requires_2fa=True, totp_token=totp_token)

        return issue_tokens(user, self._token_service, self._audit_logger)
