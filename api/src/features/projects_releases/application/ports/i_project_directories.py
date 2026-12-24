"""Organizaciones, usuarios y perfiles tal como los ven proyectos y entregas."""
from dataclasses import dataclass
from typing import List, Optional, Protocol
from uuid import UUID

from shared.domain.enums import UserRole


@dataclass(frozen=True)
class OwningOrganization:
    id: UUID


@dataclass(frozen=True)
class ProjectViewer:
    role: UserRole
    organization_id: Optional[UUID]


@dataclass(frozen=True)
class ProfileRef:
    id: UUID


class IOrganizationDirectory(Protocol):
    async def get_by_id(self, organization_id: UUID) -> Optional[OwningOrganization]: ...

    async def list_all(
        self, active_only: bool = True, skip: int = 0, limit: int = 100
    ) -> List[OwningOrganization]: ...


class IUserDirectory(Protocol):
    async def get_by_id(self, user_id: UUID) -> Optional[ProjectViewer]: ...


class IProfileCatalog(Protocol):
    async def get_by_id(self, profile_id: UUID) -> Optional[ProfileRef]: ...
