from typing import Optional, List

from features.identity.application.ports.i_user_repository import IUserRepository
from features.identity.domain.user import User
from shared.domain.enums import UserRole


class ListAllUsers:
    """Lista los usuarios de la plataforma."""

    def __init__(self, user_repository: IUserRepository) -> None:
        self._user_repo = user_repository

    async def execute(
        self,
        skip: int = 0,
        limit: int = 50,
        is_active: Optional[bool] = None,
        role: Optional[UserRole] = None,
    ) -> List[User]:
        active_only = True if is_active is None else is_active
        users = await self._user_repo.list_all(
            organization_id=None,
            active_only=active_only,
            skip=skip,
            limit=limit,
        )
        if role is not None:
            users = [u for u in users if u.role == role]
        return users
