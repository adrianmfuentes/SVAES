import logging
from typing import Dict, Any
from uuid import UUID

from features.notifications.application.ports.i_notification_repository import INotificationRepository
from features.notifications.domain.notification_subscription import NotificationSubscription
from shared.domain.exceptions import ValidationError
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent
from features.notifications.domain.notification_subscription import SUPPORTED_EVENT_TYPES


_log = logging.getLogger(__name__)


class SubscribeToEvent:
    """Suscribe a un usuario a un evento."""

    def __init__(self, notification_repository: INotificationRepository, *, audit_logger: IAuditLogger) -> None:
        self._repo = notification_repository
        self._audit_logger = audit_logger

    async def execute(
        self,
        user_id: UUID,
        event_type: str,
        enabled: bool = True,
    ) -> Dict[str, Any]:
        if event_type not in SUPPORTED_EVENT_TYPES:
            raise ValidationError(f"Tipo de evento no soportado: {event_type}")

        sub = NotificationSubscription(
            user_id=user_id,
            event_type=event_type,
            enabled=enabled,
        )
        created = await self._repo.upsert_subscription(sub)

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.NOTIFICATION_SUBSCRIBED,
            user_id=user_id,
            organization_id=None,
            resource_type="notification_subscription",
            resource_id=created.id,
            details={"event_type": event_type, "enabled": enabled},
        ))
        _log.info("Notification subscription created: user=%s", user_id)

        return {
            "id": str(created.id),
            "user_id": str(created.user_id),
            "event_type": created.event_type,
            "enabled": created.enabled,
            "created_at": created.created_at.isoformat(),
        }
