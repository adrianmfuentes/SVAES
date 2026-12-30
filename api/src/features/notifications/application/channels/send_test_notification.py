import logging
from uuid import UUID

from features.notifications.application.ports.i_notification_sender import INotificationSender
from features.notifications.application.ports.i_notification_repository import INotificationRepository
from shared.domain.exceptions import EntityNotFoundError, ValidationError
from features.notifications.domain.notification_channel import OUTBOUND_CHANNEL_TYPES


_log = logging.getLogger(__name__)


class SendTestNotification:
    """Envía un mensaje de prueba por un canal saliente."""

    def __init__(
        self,
        notification_repository: INotificationRepository,
        *,
        send_notification: INotificationSender,
    ) -> None:
        self._repo = notification_repository
        self._send_notification = send_notification

    async def execute(self, channel_id: UUID) -> bool:
        channel = await self._repo.get_channel_by_id(channel_id)
        if not channel:
            raise EntityNotFoundError(f"Canal de notificación no encontrado: {channel_id}")
        if channel.channel_type not in OUTBOUND_CHANNEL_TYPES:
            raise ValidationError(
                f"El canal '{channel.channel_type}' no soporta mensajes de prueba salientes."
            )

        ctx = {
            "release_name": "Release de ejemplo",
            "version": "1.0.0",
            "verdict": "VALID",
            "project_name": "Proyecto de prueba",
            "release_url": None,
        }
        delivered = await self._send_notification(channel, "RELEASE_VALIDATED", ctx)
        _log.info("Test notification sent: channel=%s delivered=%s", channel_id, delivered)
        return delivered
