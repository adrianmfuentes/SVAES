import logging
from typing import Optional
from uuid import UUID

from features.projects_releases.application.ports.i_project_directories import IProfileCatalog
from features.projects_releases.application.ports.i_project_repository import IProjectRepository
from features.projects_releases.domain.project import Project
from shared.domain.exceptions import EntityNotFoundError, ValidationError
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent


_log = logging.getLogger(__name__)


class UpdateProject:
    """Modifica un proyecto."""

    def __init__(
        self,
        project_repository: IProjectRepository,
        profile_repository: Optional[IProfileCatalog] = None,
        *,
        audit_logger: IAuditLogger,
    ) -> None:
        self._project_repo = project_repository
        self._profile_repo = profile_repository
        self._audit_logger = audit_logger

    async def execute(
        self,
        project_id: UUID,
        name: Optional[str] = None,
        description: Optional[str] = None,
        profile_id: Optional[UUID] = None,
    ) -> Project:
        project = await self._project_repo.get_by_id(project_id)
        if not project:
            raise EntityNotFoundError(f"Proyecto no encontrado: {project_id}")

        if profile_id is not None and self._profile_repo:
            profile = await self._profile_repo.get_by_id(profile_id)
            if not profile:
                raise ValidationError("El perfil de verificación indicado no existe.")

        if name is not None:
            project.name = name
        if description is not None:
            project.description = description
        if profile_id is not None:
            project.profile_id = profile_id

        updated = await self._project_repo.update(project)

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.PROJECT_UPDATED,
            user_id=project.organization_id,
            organization_id=project.organization_id,
            resource_type="project",
            resource_id=project_id,
            details={"name": updated.name},
        ))
        _log.info("Project updated: id=%s org=%s", project_id, project.organization_id)

        return updated
