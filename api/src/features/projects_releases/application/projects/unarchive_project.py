import logging
from uuid import UUID

from features.projects_releases.application.ports.i_project_repository import IProjectRepository
from features.projects_releases.domain.project import Project
from shared.domain.exceptions import EntityNotFoundError
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent


_log = logging.getLogger(__name__)


class UnarchiveProject:
    """Recupera un proyecto archivado."""

    def __init__(self, project_repository: IProjectRepository, *, audit_logger: IAuditLogger) -> None:
        self._project_repo = project_repository
        self._audit_logger = audit_logger

    async def execute(self, project_id: UUID) -> Project:
        project = await self._project_repo.get_by_id(project_id)
        if not project:
            raise EntityNotFoundError(f"Proyecto no encontrado: {project_id}")

        project.is_archived = False
        updated = await self._project_repo.update(project)

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.PROJECT_UNARCHIVED,
            user_id=project.organization_id,
            organization_id=project.organization_id,
            resource_type="project",
            resource_id=project_id,
            details={"name": project.name},
        ))
        _log.info("Project unarchived: id=%s org=%s", project_id, project.organization_id)

        return updated
