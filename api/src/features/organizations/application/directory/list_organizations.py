from typing import List

from features.organizations.application.ports.i_organization_repository import IOrganizationRepository
from features.organizations.domain.organization import Organization


class ListOrganizations:
    """Lista las organizaciones."""

    def __init__(self, organization_repository: IOrganizationRepository) -> None:
        self._org_repo = organization_repository

    async def execute(
        self,
        skip: int = 0,
        limit: int = 100,
        active_only: bool = True,
    ) -> List[Organization]:
        return await self._org_repo.list_all(active_only=active_only, skip=skip, limit=limit)
