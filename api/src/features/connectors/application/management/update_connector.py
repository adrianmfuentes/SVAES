import logging
from typing import Optional
from uuid import UUID, uuid4

from shared.application.i_credential_encryptor import ICredentialEncryptor
from features.connectors.application.ports.i_connector_repository import IConnectorRepository
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent
from features.connectors.domain.connector_instance import ConnectorInstance
from shared.domain.exceptions import EntityNotFoundError


_log = logging.getLogger(__name__)


class UpdateConnector:
    """Modifica nombre o credenciales de un conector."""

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
        name: Optional[str] = None,
        config: Optional[dict] = None,
        requested_by: Optional[UUID] = None,
    ) -> ConnectorInstance:
        connector = await self._connector_repo.get_by_id(connector_id)
        if not connector:
            raise EntityNotFoundError(f"Conector no encontrado: {connector_id}")

        if name:
            connector.name = name
        if config:
            connector.encrypted_credentials = self._credential_encryptor.encrypt(str(config), connector.id)

        updated = await self._connector_repo.update(connector)

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.CONNECTOR_UPDATED,
            user_id=requested_by or uuid4(),
            organization_id=connector.organization_id,
            resource_type="connector",
            resource_id=connector_id,
            details={"name": connector.name} if name else {},
        ))
        _log.info("Connector updated: id=%s org=%s", connector_id, connector.organization_id)

        return updated
