import logging
from uuid import UUID, uuid4

from features.verification.application.ports.i_profile_repository import IProfileRepository
from shared.domain.exceptions import EntityNotFoundError, ValidationError
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent


_log = logging.getLogger(__name__)


class DeleteProfile:
    """Elimina un perfil que no sea del sistema."""

    def __init__(self, profile_repository: IProfileRepository, *, audit_logger: IAuditLogger) -> None:
        self._profile_repo = profile_repository
        self._audit_logger = audit_logger

    async def execute(self, profile_id: UUID, requested_by: UUID) -> None:
        profile = await self._profile_repo.get_by_id(profile_id)
        if not profile:
            raise EntityNotFoundError(f"Perfil no encontrado: {profile_id}")
        if profile.is_system:
            raise ValidationError("El perfil del sistema no puede ser eliminado.")
        org_id = profile.organization_id
        await self._profile_repo.delete(profile_id)
        self._audit_logger.log(AuditEntry(
            event=AuditEvent.PROFILE_DELETED,
            user_id=uuid4(),
            organization_id=org_id,
            resource_type="profile",
            resource_id=profile_id,
            details={"name": profile.name},
        ))
        _log.info("Profile deleted: id=%s org=%s", profile_id, org_id)
