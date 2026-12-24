from typing import Dict, Any
from uuid import UUID

from features.notifications.application.ports.i_notification_repository import INotificationRepository
from features.notifications.domain.notification_subscription import EVENT_PREFERENCE_MAP


class GetNotificationPreferences:
    """Consulta las preferencias de aviso de un usuario."""

    def __init__(self, notification_repository: INotificationRepository) -> None:
        self._repo = notification_repository

    async def execute(self, user_id: UUID) -> Dict[str, Any]:
        subscriptions = await self._repo.list_subscriptions(user_id)

        prefs: Dict[str, Any] = {
            "release_validated": True,
            "release_invalidated": True,
            "release_pending_reminder": False,
            "weekly_digest": True,
        }

        for sub in subscriptions:
            pref_key = EVENT_PREFERENCE_MAP.get(sub.event_type)
            if pref_key:
                prefs[pref_key] = sub.enabled

        return prefs
