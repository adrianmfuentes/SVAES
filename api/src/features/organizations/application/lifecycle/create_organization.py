from uuid import UUID

from features.organizations.application.lifecycle.provision_organization import ProvisionOrganization
from features.organizations.domain.organization import Organization
from shared.application.i_unit_of_work import IUnitOfWork


class CreateOrganization:
    """Alta de una organización en su propia transacción."""

    def __init__(self, provision: ProvisionOrganization, unit_of_work: IUnitOfWork) -> None:
        self._provision = provision
        self._unit_of_work = unit_of_work

    async def execute(self, name: str, slug: str, owner_id: UUID) -> Organization:
        async with self._unit_of_work.transaction():
            return await self._provision.execute(name, slug, owner_id)
