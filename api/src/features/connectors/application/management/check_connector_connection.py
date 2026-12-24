import logging
import ast
from datetime import datetime, timezone
from uuid import UUID

from shared.application.safe_error import safe_exception_message as _redact_exc
from shared.application.i_credential_encryptor import ICredentialEncryptor
from features.connectors.application.ports.i_connector_repository import IConnectorRepository
from features.connectors.application.ports.i_connector_registry import IConnectorRegistry
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent
from features.connectors.domain.connector_instance import ConnectorInstance
from shared.domain.enums import ConnectorStatus
from shared.domain.exceptions import EntityNotFoundError, ValidationError
from features.connectors.application.connector_implementation import resolve_implementation


_log = logging.getLogger(__name__)


class CheckConnectorConnection:
    """Prueba la conexión de un conector y guarda su estado."""

    def __init__(
        self,
        connector_repository: IConnectorRepository,
        connector_registry: IConnectorRegistry,
        *,
        credential_encryptor: ICredentialEncryptor,
        audit_logger: IAuditLogger,
    ) -> None:
        self._connector_repo = connector_repository
        self._connector_registry = connector_registry
        self._credential_encryptor = credential_encryptor
        self._audit_logger = audit_logger

    async def execute(self, connector_id: UUID, requested_by: UUID) -> ConnectorInstance:
        connector = await self._connector_repo.get_by_id(connector_id)
        if not connector:
            raise EntityNotFoundError(f"Conector no encontrado: {connector_id}")

        from shared.domain.exceptions import ConnectorConnectionFailedError

        connector_impl = resolve_implementation(self._connector_registry, connector.connector_implementation)
        if not connector_impl:
            raise ValidationError(f"Implementación '{connector.connector_implementation}' no soportada")


        connection_ok = False
        try:
            decrypted_config = ast.literal_eval(
                self._credential_encryptor.decrypt(connector.encrypted_credentials, connector.id)
            )
            connection_ok = await connector_impl.test_connection(decrypted_config)
        except Exception as exc:
            _log.error("Connector test failed: id=%s org=%s error=%s", connector_id, connector.organization_id, _redact_exc(exc))

        connector.last_tested_at = datetime.now(timezone.utc)
        connector.status = ConnectorStatus.ACTIVO if connection_ok else ConnectorStatus.ERROR
        updated = await self._connector_repo.update(connector)

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.CONNECTOR_TESTED,
            user_id=requested_by,
            organization_id=connector.organization_id,
            resource_type="connector",
            resource_id=connector_id,
            details={"success": connection_ok, "implementation": connector.connector_implementation},
        ))
        _log.info("Connector tested: id=%s org=%s result=%s", connector_id, connector.organization_id, connection_ok)

        if not connection_ok:
            raise ConnectorConnectionFailedError(f"Error al probar conexión del conector: {connector_id}")

        return updated
