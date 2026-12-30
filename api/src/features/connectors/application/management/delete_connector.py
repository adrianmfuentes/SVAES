import logging
from uuid import UUID

from features.connectors.application.ports.i_connector_repository import IConnectorRepository
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent
from shared.domain.exceptions import EntityNotFoundError


_log = logging.getLogger(__name__)


class DeleteConnector:
    """Elimina un conector."""

    def __init__(self, connector_repository: IConnectorRepository, *, audit_logger: IAuditLogger) -> None:
        self._connector_repo = connector_repository
        self._audit_logger = audit_logger

    async def execute(self, connector_id: UUID, requested_by: UUID) -> None:
        connector = await self._connector_repo.get_by_id(connector_id)
        if not connector:
            raise EntityNotFoundError(f"Conector no encontrado: {connector_id}")

        org_id = connector.organization_id
        await self._connector_repo.delete(connector_id)

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.CONNECTOR_DELETED,
            user_id=requested_by,
            organization_id=org_id,
            resource_type="connector",
            resource_id=connector_id,
            details={"name": connector.name},
        ))
        _log.info("Connector deleted: id=%s org=%s", connector_id, org_id)
