import logging
from uuid import UUID

from shared.domain.exceptions import EntityNotFoundError, ValidationError
from features.identity.application.ports.i_api_key_repository import IAPIKeyRepository
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent


_log = logging.getLogger(__name__)


class RevokeApiKey:
    """Revoca una clave API propia."""

    def __init__(self, api_key_repository: IAPIKeyRepository, *, audit_logger: IAuditLogger) -> None:
        self._repo = api_key_repository
        self._audit_logger = audit_logger

    async def execute(self, key_id: UUID, user_id: UUID) -> dict:
        if not key_id:
            raise ValidationError("key_id es requerido")

        api_key = await self._repo.get_by_id(key_id)
        if not api_key:
            raise EntityNotFoundError(f"API key no encontrado: {key_id}")
        if api_key.user_id != user_id:
            raise EntityNotFoundError(f"API key no encontrado: {key_id}")

        api_key.is_active = False
        updated = await self._repo.update(api_key)

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.API_KEY_REVOKED,
            user_id=user_id,
            organization_id=api_key.organization_id,
            resource_type="api_key",
            resource_id=key_id,
            details={"name": api_key.name},
        ))
        _log.info("API key revoked: id=%s user=%s", key_id, user_id)

        return {"id": str(updated.id), "is_active": updated.is_active}
