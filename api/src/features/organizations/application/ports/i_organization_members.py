"""Lo que `organizations` necesita saber de los usuarios y sus membresías."""
from dataclasses import dataclass
from typing import Optional, Protocol
from uuid import UUID

from shared.domain.enums import UserRole


@dataclass(frozen=True)
class Member:
    id: UUID
    role: UserRole


class IOrganizationMembers(Protocol):
    async def get_by_id(self, user_id: UUID) -> Optional[Member]: ...

    async def join(self, user_id: UUID, organization_id: UUID) -> None:
        """La organización pasa a ser la activa del usuario y se crea su membresía con su rol."""

    async def demote_to_operator(self, user_id: UUID, organization_id: UUID) -> None:
        """Degrada a OPERATOR; la membresía solo se actualiza si ya existe."""

    async def promote_to_manager(self, user_id: UUID, organization_id: UUID) -> None:
        """Promociona a MANAGER, creando la membresía si no existe."""
