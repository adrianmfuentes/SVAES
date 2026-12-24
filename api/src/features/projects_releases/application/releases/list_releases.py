from uuid import UUID

from features.projects_releases.application.ports.i_release_repository import IReleaseRepository
from features.projects_releases.domain.release import Release


class ListReleases:
    """Lista las entregas de un proyecto."""

    def __init__(self, release_repository: IReleaseRepository) -> None:
        self.release_repository = release_repository

    async def execute(self, project_id: UUID, skip: int = 0, limit: int = 50) -> list[Release]:
        return await self.release_repository.list_by_project(project_id, skip, limit)
