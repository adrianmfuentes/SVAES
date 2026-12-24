import logging
import secrets
from typing import Optional, Tuple
from uuid import UUID

from shared.application.i_credential_encryptor import ICredentialEncryptor
from features.connectors.application.ports.i_connector_repository import IConnectorRepository
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent
from features.connectors.domain.connector_instance import ConnectorInstance
from shared.domain.exceptions import EntityNotFoundError, ValidationError


_log = logging.getLogger(__name__)


class ConfigureWebhook:
    """Activa el webhook entrante de un conector de código y gestiona su secreto."""

    def __init__(
        self,
        connector_repository: IConnectorRepository,
        *,
        credential_encryptor: ICredentialEncryptor,
        audit_logger: IAuditLogger,
    ) -> None:
        self._connector_repo = connector_repository
        self._credential_encryptor = credential_encryptor
        self._audit_logger = audit_logger

    async def execute(
        self,
        connector_id: UUID,
        enabled: bool,
        requested_by: UUID,
        regenerate_secret: bool = False,
    ) -> Tuple[ConnectorInstance, Optional[str]]:
        connector = await self._connector_repo.get_by_id(connector_id)
        if not connector:
            raise EntityNotFoundError(f"Conector no encontrado: {connector_id}")
        if connector.connector_type != "REPO_CODIGO":
            raise ValidationError(
                "Los webhooks entrantes solo están disponibles para conectores de tipo REPO_CODIGO."
            )

        plaintext_secret: Optional[str] = None
        if enabled and (regenerate_secret or not connector.webhook_secret_encrypted):
            plaintext_secret = secrets.token_urlsafe(32)
            connector.webhook_secret_encrypted = self._credential_encryptor.encrypt(plaintext_secret, connector.id)

        connector.webhook_enabled = enabled
        updated = await self._connector_repo.update(connector)

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.CONNECTOR_UPDATED,
            user_id=requested_by,
            organization_id=connector.organization_id,
            resource_type="connector",
            resource_id=connector_id,
            details={"webhook_enabled": enabled},
        ))
        _log.info("Connector webhook configured: id=%s enabled=%s", connector_id, enabled)

        return updated, plaintext_secret
