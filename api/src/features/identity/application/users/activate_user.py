import logging
from uuid import UUID

from features.identity.application.ports.i_user_repository import IUserRepository
from features.identity.domain.user import User
from shared.domain.exceptions import EntityNotFoundError


_log = logging.getLogger(__name__)


class ActivateUser:
    """Reactiva un usuario."""

    def __init__(self, user_repository: IUserRepository) -> None:
        self._user_repo = user_repository

    async def execute(self, user_id: UUID) -> User:
        user = await self._user_repo.get_by_id(user_id)
        if not user:
            raise EntityNotFoundError(f"Usuario no encontrado: {user_id}")

        user.is_active = True
        updated = await self._user_repo.update(user)
        _log.info("User activated: id=%s", user_id)
        return updated
