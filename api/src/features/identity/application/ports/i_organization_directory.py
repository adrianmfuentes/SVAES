"""Lo que `identity` necesita de las organizaciones."""
from dataclasses import dataclass
from typing import Optional, Protocol
from uuid import UUID


@dataclass(frozen=True)
class OrganizationSummary:
    id: UUID
    name: str
    slug: str
    owner_id: Optional[UUID]


class IOrganizationDirectory(Protocol):
    async def get_by_id(self, organization_id: UUID) -> Optional[OrganizationSummary]: ...

    async def delete(self, organization_id: UUID) -> None: ...
