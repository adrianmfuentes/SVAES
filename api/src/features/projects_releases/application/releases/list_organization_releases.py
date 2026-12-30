from typing import Optional
from uuid import UUID

from features.projects_releases.application.ports.i_release_repository import IReleaseRepository
from features.projects_releases.domain.release import Release


class ListOrganizationReleases:
    """Lista las entregas de una organización."""

    def __init__(self, release_repository: IReleaseRepository) -> None:
        self.release_repository = release_repository

    async def execute(self, organization_id: Optional[UUID] = None, skip: int = 0, limit: int = 200) -> list[Release]:
        return await self.release_repository.list_by_organization(organization_id, skip, limit)
