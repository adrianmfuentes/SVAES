from typing import Optional
from uuid import UUID

from features.notifications.application.ports.i_notification_repository import INotificationRepository
from features.notifications.domain.notification_subscription import NotificationSubscription
from features.notifications.application.preferences.get_notification_preferences import GetNotificationPreferences


class UpdateNotificationPreferences:
    """Modifica las preferencias de aviso de un usuario."""

    def __init__(self, notification_repository: INotificationRepository) -> None:
        self._repo = notification_repository

    async def execute(
        self,
        user_id: UUID,
        release_validated: Optional[bool] = None,
        release_invalidated: Optional[bool] = None,
        release_pending_reminder: Optional[bool] = None,
        weekly_digest: Optional[bool] = None,
    ):
        updates = {
            "RELEASE_VALIDATED": release_validated,
            "RELEASE_INVALIDATED": release_invalidated,
            "RELEASE_PENDING": release_pending_reminder,
            "WEEKLY_DIGEST": weekly_digest,
        }

        for event_type, enabled in updates.items():
            if enabled is not None:
                sub = NotificationSubscription(
                    user_id=user_id,
                    event_type=event_type,
                    enabled=enabled,
                )
                await self._repo.upsert_subscription(sub)

        return await GetNotificationPreferences(self._repo).execute(user_id)
