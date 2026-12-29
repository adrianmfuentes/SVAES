from typing import Optional, List
from uuid import UUID

from features.identity.application.ports.i_user_membership_repository import IUserMembershipRepository
from features.identity.domain.user import UserMembership


class ListUserOrganizations:
    """Lista las organizaciones de una cuenta."""

    def __init__(self, user_membership_repository: Optional[IUserMembershipRepository] = None) -> None:
        self._membership_repo = user_membership_repository

    async def execute(self, user_id: UUID, skip: int = 0, limit: Optional[int] = None) -> List[UserMembership]:
        if not self._membership_repo:
            return []
        return await self._membership_repo.list_by_user(user_id, skip, limit)
