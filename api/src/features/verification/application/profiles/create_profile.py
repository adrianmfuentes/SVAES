import logging
from typing import Optional
from uuid import UUID, uuid4

from features.verification.application.ports.i_profile_repository import IProfileRepository
from features.verification.domain.verification_profile import VerificationProfile
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent


_log = logging.getLogger(__name__)


class CreateProfile:
    """Crea un perfil de verificación; solo puede haber uno por defecto."""

    def __init__(self, profile_repository: IProfileRepository, *, audit_logger: IAuditLogger) -> None:
        self._profile_repo = profile_repository
        self._audit_logger = audit_logger

    async def execute(
        self,
        organization_id: UUID,
        name: str,
        description: str = "",
        is_default: bool = False,
        requested_by: Optional[UUID] = None,
    ) -> VerificationProfile:
        # El anterior por defecto solo se desmarca si la creación prospera (nombre libre).
        previous = await self._profile_repo.get_default_for_organization(organization_id) if is_default else None

        profile = VerificationProfile(
            id=uuid4(),
            organization_id=organization_id,
            name=name,
            description=description,
            is_default=is_default,
            rules=[],
        )
        created = await self._profile_repo.create(profile)
        if previous:
            previous.is_default = False
            await self._profile_repo.update(previous)
        self._audit_logger.log(AuditEntry(
            event=AuditEvent.PROFILE_CREATED,
            user_id=requested_by or uuid4(),
            organization_id=organization_id,
            resource_type="profile",
            resource_id=created.id,
            details={"name": name, "is_default": is_default},
        ))
        _log.info("Profile created: by=%s org=%s name=%s is_default=%s", requested_by, organization_id, name, is_default)
        return created
