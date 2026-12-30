from typing import Optional, List
from uuid import UUID

from features.identity.application.ports.i_custom_role_repository import ICustomRoleRepository
from features.identity.domain.custom_role import CustomRole


class ListRoles:
    """Lista los roles de una organización."""

    def __init__(self, custom_role_repository: ICustomRoleRepository) -> None:
        self._repo = custom_role_repository

    async def execute(self, organization_id: UUID, skip: int = 0, limit: Optional[int] = None) -> List[CustomRole]:
        return await self._repo.list_by_organization(organization_id, skip, limit)
