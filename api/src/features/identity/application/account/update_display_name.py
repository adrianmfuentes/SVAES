from typing import Optional
from uuid import UUID

from features.identity.application.ports.i_user_repository import IUserRepository
from features.identity.domain.user import User
from shared.domain.exceptions import EntityNotFoundError


class UpdateDisplayName:
    """Cambia el nombre visible de la cuenta."""

    def __init__(self, user_repository: IUserRepository) -> None:
        self._user_repo = user_repository

    async def execute(self, user_id: UUID, display_name: Optional[str] = None) -> User:
        user = await self._user_repo.get_by_id(user_id)
        if not user:
            raise EntityNotFoundError(f"Usuario no encontrado: {user_id}")

        if display_name:
            user.display_name = display_name

        return await self._user_repo.update(user)
