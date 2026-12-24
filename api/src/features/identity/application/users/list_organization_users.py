from typing import Optional, List
from uuid import UUID

from features.identity.application.ports.i_user_repository import IUserRepository
from features.identity.application.ports.i_user_membership_repository import IUserMembershipRepository
from features.identity.domain.user import User


class ListOrganizationUsers:
    """Lista los miembros de una organización."""

    def __init__(
        self,
        user_repository: IUserRepository,
        user_membership_repository: Optional[IUserMembershipRepository] = None,
    ) -> None:
        self._user_repo = user_repository
        self._membership_repo = user_membership_repository

    async def execute(self, organization_id: UUID, skip: int = 0, limit: int = 50) -> List[User]:
        if not self._membership_repo:
            return await self._user_repo.list_all(organization_id=organization_id, skip=skip, limit=limit)

        memberships = await self._membership_repo.list_by_organization(organization_id, skip=skip, limit=limit)
        users: List[User] = []
        for membership in memberships:
            member = await self._user_repo.get_by_id(membership.user_id)
            if member:
                member.is_platform_admin = False  # el listado muestra el rol en esta organización
                member.role = membership.role
                users.append(member)
        return users
