from typing import Optional
from uuid import UUID

from features.projects_releases.application.ports.i_project_repository import IProjectRepository
from features.projects_releases.domain.project import Project


class GetProject:
    """Consulta un proyecto."""

    def __init__(self, project_repository: IProjectRepository) -> None:
        self._project_repo = project_repository

    async def execute(self, project_id: UUID) -> Optional[Project]:
        return await self._project_repo.get_by_id(project_id)
