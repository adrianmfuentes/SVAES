"""Puertos de `identity` sobre los repositorios de `organizations`."""
from uuid import UUID

from features.identity.application.ports.i_organization_directory import OrganizationSummary
from features.organizations.application.ports.i_organization_repository import IOrganizationRepository


class OrganizationDirectory:
    def __init__(self, organizations: IOrganizationRepository) -> None:
        self._organizations = organizations

    async def get_by_id(self, organization_id: UUID) -> OrganizationSummary | None:
        org = await self._organizations.get_by_id(organization_id)
        if not org:
            return None
        return OrganizationSummary(id=org.id, name=org.name, slug=org.slug, owner_id=org.owner_id)

    async def delete(self, organization_id: UUID) -> None:
        await self._organizations.delete(organization_id)
