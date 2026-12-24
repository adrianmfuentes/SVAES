from typing import List, Optional
from uuid import UUID

from features.projects_releases.application.ports.i_project_directories import IOrganizationDirectory, IUserDirectory
from features.projects_releases.application.ports.i_project_repository import IProjectRepository
from features.projects_releases.domain.project import Project
from shared.domain.enums import UserRole


class ListAccessibleProjects:
    """Proyectos visibles para un usuario."""

    def __init__(
        self,
        project_repository: IProjectRepository,
        organization_repository: IOrganizationDirectory,
        user_repository: Optional[IUserDirectory] = None,
    ) -> None:
        self._project_repo = project_repository
        self._org_repo = organization_repository
        self._user_repo = user_repository

    async def execute(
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
