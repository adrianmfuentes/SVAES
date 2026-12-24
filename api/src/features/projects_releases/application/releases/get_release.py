from uuid import UUID

from features.projects_releases.application.ports.i_release_repository import IReleaseRepository
from features.projects_releases.domain.release import Release


class GetRelease:
    """Consulta una entrega."""

    def __init__(self, release_repository: IReleaseRepository) -> None:
        self.release_repository = release_repository

    async def execute(self, release_id: UUID) -> Release | None:
        return await self.release_repository.get_by_id(release_id)
