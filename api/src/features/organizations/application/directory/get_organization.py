from typing import Optional
from uuid import UUID

from features.organizations.application.ports.i_organization_repository import IOrganizationRepository
from features.organizations.domain.organization import Organization


class GetOrganization:
    """Consulta una organización."""

    def __init__(self, organization_repository: IOrganizationRepository) -> None:
        self._org_repo = organization_repository

    async def execute(self, organization_id: UUID) -> Optional[Organization]:
        return await self._org_repo.get_by_id(organization_id)
