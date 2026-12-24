import logging
from typing import Optional
from uuid import UUID

from features.projects_releases.application.ports.i_release_repository import IReleaseRepository
from features.projects_releases.application.ports.i_project_repository import IProjectRepository
from features.projects_releases.application.ports.i_project_directories import IProfileCatalog
from features.projects_releases.domain.release import Release
from shared.domain.enums import ReleaseStatus
from shared.domain.exceptions import ValidationError
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent
from features.projects_releases.domain.release import is_valid_semver


_log = logging.getLogger(__name__)


class CreateRelease:
    """Crea una entrega en borrador."""

    def __init__(
        self,
        release_repository: IReleaseRepository,
        project_repository: IProjectRepository,
        profile_repository: IProfileCatalog,
        *,
        audit_logger: IAuditLogger,
    ) -> None:
        self.release_repository = release_repository
        self.project_repository = project_repository
        self.profile_repository = profile_repository
        self._audit_logger = audit_logger

    async def execute(
        self,
        name: str,
        version: str,
        project_id: UUID,
        user_id: UUID,
        description: str = "",
        profile_id: Optional[UUID] = None,
    ) -> Release:
        if not is_valid_semver(version):
            raise ValidationError("La versión debe cumplir SemVer 2.0.0")

        project = await self.project_repository.get_by_id(project_id)
        if not project:
            raise ValidationError("El proyecto indicado no existe.")
        if project.is_archived:
            raise ValidationError("No se puede crear una entrega en un proyecto archivado.")

        resolved_profile_id = profile_id if profile_id is not None else project.profile_id

        if resolved_profile_id is not None:
            profile = await self.profile_repository.get_by_id(resolved_profile_id)
            if not profile:
                raise ValidationError("El perfil de verificación asociado al proyecto no existe.")

        new_release = Release(
            name=name,
            version=version,
            project_id=project_id,
            profile_id=resolved_profile_id,
            created_by=user_id,
            status=ReleaseStatus.BORRADOR
        )

        await self.release_repository.create(new_release)

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.RELEASE_CREATED,
            user_id=user_id,
            organization_id=project.organization_id,
            resource_type="release",
            resource_id=new_release.id,
            details={"name": name, "version": version},
        ))
        _log.info("Release created: id=%s project=%s", new_release.id, project_id)

        return new_release
