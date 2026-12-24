import logging
from types import EllipsisType
from typing import Optional
from uuid import UUID, uuid4
from collections.abc import Callable

from features.verification.application.ports.i_profile_repository import IProfileRepository
from features.verification.domain.verification_profile import VerificationProfile
from shared.domain.exceptions import EntityNotFoundError, ValidationError
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent


_log = logging.getLogger(__name__)


def _validate_schedule(schedule: Optional[str], is_valid: Callable[[str], bool]) -> None:
    """`schedule` es una expresión cron de 5 campos (minuto hora dia mes dia_semana)
    que dispara re-verificaciones automáticas (ver scheduler_worker.py). `None`/""
    desactiva el cronograma, así que solo se valida cuando trae contenido.
    """
    if not schedule:
        return
    if not is_valid(schedule):
        raise ValidationError(f"Expresión cron inválida: '{schedule}'")


class UpdateProfile:
    """Modifica un perfil, incluida su programación periódica."""

    def __init__(
        self,
        profile_repository: IProfileRepository,
        *,
        audit_logger: IAuditLogger,
        schedule_is_valid: Callable[[str], bool],
    ) -> None:
        self._profile_repo = profile_repository
        self._audit_logger = audit_logger
        self._schedule_is_valid = schedule_is_valid

    async def execute(
        self,
        profile_id: UUID,
        name: Optional[str] = None,
        description: Optional[str] = None,
        is_default: Optional[bool] = None,
        schedule: Optional[str] | EllipsisType = ...,
        requested_by: Optional[UUID] = None,
    ) -> VerificationProfile:
        if schedule is not ...:
            _validate_schedule(schedule, self._schedule_is_valid)
        profile = await self._profile_repo.get_by_id(profile_id)
        if not profile:
            raise EntityNotFoundError(f"Perfil no encontrado: {profile_id}")

        if is_default and not profile.is_default:
            if profile.organization_id is None:
                raise ValidationError("El perfil no pertenece a ninguna organización")
            existing_default = await self._profile_repo.get_default_for_organization(profile.organization_id)
            if existing_default:
                existing_default.is_default = False
                await self._profile_repo.update(existing_default)

        if name is not None:
            profile.name = name
        if description is not None:
            profile.description = description
        if is_default is not None:
            profile.is_default = is_default
        if schedule is not ...:
            profile.schedule = schedule
            profile.schedule_last_run_at = None

        updated = await self._profile_repo.update(profile)
        self._audit_logger.log(AuditEntry(
            event=AuditEvent.PROFILE_UPDATED,
            user_id=uuid4(),
            organization_id=updated.organization_id,
            resource_type="profile",
            resource_id=profile_id,
            details={"name": updated.name, "schedule": updated.schedule},
        ))
        _log.info("Profile updated: id=%s org=%s", profile_id, updated.organization_id)
        return updated
