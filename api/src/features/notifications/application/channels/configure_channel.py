import logging
from typing import Dict, Any
from uuid import UUID

from features.notifications.application.ports.i_notification_repository import INotificationRepository
from features.notifications.domain.notification_channel import NotificationChannel
from shared.domain.exceptions import ValidationError
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent
from features.notifications.domain.notification_channel import SUPPORTED_CHANNEL_TYPES


_log = logging.getLogger(__name__)


class ConfigureChannel:
    """Da de alta un canal de una organización."""

    def __init__(self, notification_repository: INotificationRepository, *, audit_logger: IAuditLogger) -> None:
        self._repo = notification_repository
        self._audit_logger = audit_logger

    async def execute(
        self,
        organization_id: UUID,
        channel_type: str,
        enabled: bool,
        config_data: Dict[str, Any],
    ):
        if channel_type not in SUPPORTED_CHANNEL_TYPES:
            raise ValidationError(f"Tipo de canal no soportado: {channel_type}")

        channel = NotificationChannel(
            organization_id=organization_id,
            channel_type=channel_type,
            enabled=enabled,
            config_data=config_data,
        )
        created = await self._repo.create_channel(channel)

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.NOTIFICATION_CHANNEL_CREATED,
            user_id=UUID(int=0),
            organization_id=organization_id,
            resource_type="notification_channel",
            resource_id=created.id,
            details={"channel_type": channel_type, "enabled": enabled},
        ))
        _log.info("Notification channel configured: org=%s type=%s enabled=%s", organization_id, channel_type, enabled)

        return created
