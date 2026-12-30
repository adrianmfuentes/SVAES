import logging
from uuid import UUID

from features.notifications.application.ports.i_notification_repository import INotificationRepository
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent


_log = logging.getLogger(__name__)


class UnsubscribeFromEvent:
    """Anula la suscripción de un usuario a un evento."""

    def __init__(self, notification_repository: INotificationRepository, *, audit_logger: IAuditLogger) -> None:
        self._repo = notification_repository
        self._audit_logger = audit_logger

    async def execute(self, user_id: UUID, event_type: str):
        await self._repo.delete_subscription(user_id, event_type)

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.NOTIFICATION_UNSUBSCRIBED,
            user_id=user_id,
            organization_id=None,
            resource_type="notification_subscription",
            resource_id=None,
            details={"event_type": event_type},
        ))
        _log.info("Notification unsubscription: user=%s", user_id)
