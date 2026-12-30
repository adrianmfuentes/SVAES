"""Alta de la organización de un solicitante de acceso."""
from typing import Protocol
from uuid import UUID


class IOrganizationProvisioner(Protocol):
    async def create_organization(self, name: str, slug: str, owner_id: UUID) -> object: ...
