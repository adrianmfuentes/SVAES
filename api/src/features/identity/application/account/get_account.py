from typing import Optional
from uuid import UUID

from features.identity.application.ports.i_user_repository import IUserRepository
from features.identity.domain.user import User


class GetAccount:
    """Consulta los datos de una cuenta."""

    def __init__(self, user_repository: IUserRepository) -> None:
        self._user_repo = user_repository

    async def execute(self, user_id: UUID) -> Optional[User]:
        return await self._user_repo.get_by_id(user_id)
