"""Puertos de `notifications` sobre los repositorios de `identity`."""
from uuid import UUID

from features.identity.application.ports.i_user_repository import IUserRepository
from features.notifications.application.ports.i_user_directory import NotificationUser


class NotificationUsers:
    def __init__(self, users: IUserRepository) -> None:
        self._users = users

    async def get_by_id(self, user_id: UUID) -> NotificationUser | None:
        user = await self._users.get_by_id(user_id)
        return NotificationUser(organization_id=user.organization_id) if user else None
