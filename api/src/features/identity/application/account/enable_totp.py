from uuid import UUID

from features.identity.application.ports.i_totp_authenticator import ITotpAuthenticator
from features.identity.application.ports.i_user_repository import IUserRepository
from shared.domain.exceptions import ValidationError
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent


class EnableTotp:
    """Activa el 2FA tras validar un código."""

    def __init__(
        self,
        user_repository: IUserRepository,
        *,
        totp_service: ITotpAuthenticator,
        audit_logger: IAuditLogger,
    ) -> None:
        self._user_repo = user_repository
        self._totp = totp_service
        self._audit_logger = audit_logger

    async def execute(self, user_id: UUID, code: str) -> None:

        user = await self._user_repo.get_by_id(user_id)
        if not user or not user.totp_secret:
            raise ValidationError("Inicia la configuración 2FA primero")

        if user.totp_enabled:
            raise ValidationError("El 2FA ya está activado")

        if not self._totp.verify(user.totp_secret, code):
            raise ValidationError("Código inválido. Verifica que tu aplicación esté sincronizada.")

        user.totp_enabled = True
        await self._user_repo.update(user)

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.TOTP_ENABLED,
            user_id=user.id,
            organization_id=user.organization_id,
            resource_type="user",
            resource_id=user.id,
        ))
