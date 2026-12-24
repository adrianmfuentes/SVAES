from abc import ABC, abstractmethod
from typing import List, Optional
from uuid import UUID

from features.organizations.domain.organization import Organization


class IOrganizationService(ABC):
    @abstractmethod
    async def create_organization(
        self,
        name: str,
        slug: str,
        owner_id: Optional[UUID] = None,
    ) -> Organization:
        pass

    @abstractmethod
    async def get_organization(self, organization_id: UUID) -> Optional[Organization]:
        pass

    @abstractmethod
    async def list_organizations(
        self,
        skip: int = 0,
        limit: int = 100,
        active_only: bool = True,
    ) -> List[Organization]:
        pass

    @abstractmethod
    async def restore_organization(self, organization_id: UUID) -> Organization:
        pass

    @abstractmethod
    async def transfer_ownership(
        self,
        organization_id: UUID,
        new_owner_id: UUID,
        requested_by: UUID,
    ) -> Organization:
        pass

    @abstractmethod
    async def delete_organization(self, organization_id: UUID) -> None:
        pass
