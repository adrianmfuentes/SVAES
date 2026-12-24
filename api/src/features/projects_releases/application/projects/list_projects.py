from typing import List
from uuid import UUID

from features.projects_releases.application.ports.i_project_repository import IProjectRepository
from features.projects_releases.domain.project import Project


class ListProjects:
    """Lista los proyectos de una organización."""

    def __init__(self, project_repository: IProjectRepository) -> None:
        self._project_repo = project_repository

    async def execute(
        self,
        organization_id: UUID,
        skip: int = 0,
        limit: int = 50,
    ) -> List[Project]:
        return await self._project_repo.list_by_organization(organization_id, skip=skip, limit=limit)
