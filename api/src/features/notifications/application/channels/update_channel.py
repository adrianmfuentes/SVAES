import logging
from typing import Optional, Dict, Any
from uuid import UUID

from features.notifications.application.ports.i_notification_repository import INotificationRepository
from shared.domain.exceptions import EntityNotFoundError
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent


_log = logging.getLogger(__name__)


class UpdateChannel:
    """Modifica un canal configurado."""

    def __init__(self, notification_repository: INotificationRepository, *, audit_logger: IAuditLogger) -> None:
        self._repo = notification_repository
        self._audit_logger = audit_logger

    async def execute(
        self,
        channel_id: UUID,
        enabled: Optional[bool] = None,
        config_data: Optional[Dict[str, Any]] = None,
    ):
        channel = await self._repo.get_channel_by_id(channel_id)
        if not channel:
            raise EntityNotFoundError(f"Canal de notificación no encontrado: {channel_id}")

        if enabled is not None:
            channel.enabled = enabled
        if config_data is not None:
            channel.config_data = config_data

        updated = await self._repo.update_channel(channel)

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.NOTIFICATION_CHANNEL_UPDATED,
            user_id=UUID(int=0),
            organization_id=channel.organization_id,
            resource_type="notification_channel",
            resource_id=channel_id,
            details={"channel_type": channel.channel_type, "enabled": channel.enabled},
        ))
        _log.info("Notification channel updated: id=%s type=%s", channel_id, channel.channel_type)

        return updated
