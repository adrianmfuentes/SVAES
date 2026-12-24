import logging
from typing import List, Optional
from uuid import UUID

from features.projects_releases.application.ports.i_project_directories import (
    IOrganizationDirectory,
    IProfileCatalog,
    IUserDirectory,
)
from features.projects_releases.application.ports.i_project_repository import IProjectRepository
from features.projects_releases.application.ports.i_project_service import IProjectService
from features.projects_releases.domain.project import Project
from shared.domain.enums import UserRole
from shared.domain.exceptions import EntityNotFoundError, ValidationError
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent

_log = logging.getLogger(__name__)


class ProjectService(IProjectService):
    def __init__(
        self,
        project_repository: IProjectRepository,
        organization_repository: IOrganizationDirectory,
        user_repository: Optional[IUserDirectory] = None,
        profile_repository: Optional[IProfileCatalog] = None,
        *,
        audit_logger: IAuditLogger,
    ) -> None:
        self._project_repo = project_repository
        self._org_repo = organization_repository
        self._user_repo = user_repository
        self._profile_repo = profile_repository
        self._audit_logger = audit_logger

    async def create_project(
        self,
        organization_id: UUID,
        name: str,
        description: str,
        profile_id: UUID,
    ) -> Project:
        org = await self._org_repo.get_by_id(organization_id)
        if not org:
            raise EntityNotFoundError(f"Organización no encontrada: {organization_id}")

        project = Project(
            organization_id=organization_id,
            name=name,
            description=description,
            profile_id=profile_id,
        )
        return await self._project_repo.create(project)

    async def list_accessible_projects(
        self,
        user_id: UUID,
        skip: int = 0,
        limit: int = 50,
    ) -> List[Project]:
        if self._user_repo:
            user = await self._user_repo.get_by_id(user_id)
            if user and user.role == UserRole.U3:
                orgs = await self._org_repo.list_all(active_only=True, skip=0, limit=1000)
                projects: List[Project] = []
                for org in orgs:
                    org_projects = await self._project_repo.list_by_organization(org.id, skip=0, limit=1000)
                    projects.extend(org_projects)
                return projects[skip : skip + limit]
            if user and user.organization_id:
                return await self._project_repo.list_by_organization(
                    user.organization_id, skip=skip, limit=limit
                )
        return []

    async def list_projects(
        self,
        organization_id: UUID,
        skip: int = 0,
        limit: int = 50,
    ) -> List[Project]:
        return await self._project_repo.list_by_organization(organization_id, skip=skip, limit=limit)

    async def get_project(self, project_id: UUID) -> Optional[Project]:
        return await self._project_repo.get_by_id(project_id)

    async def update_project(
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

    async def archive_project(self, project_id: UUID) -> Project:
        project = await self._project_repo.get_by_id(project_id)
        if not project:
            raise EntityNotFoundError(f"Proyecto no encontrado: {project_id}")

        project.is_archived = True
        updated = await self._project_repo.update(project)

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.PROJECT_ARCHIVED,
            user_id=project.organization_id,
            organization_id=project.organization_id,
            resource_type="project",
            resource_id=project_id,
            details={"name": project.name},
        ))
        _log.info("Project archived: id=%s org=%s", project_id, project.organization_id)

        return updated

    async def unarchive_project(self, project_id: UUID) -> Project:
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
