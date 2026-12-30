import logging
from uuid import UUID, uuid4

from shared.application.i_credential_encryptor import ICredentialEncryptor
from features.connectors.application.ports.i_connector_repository import IConnectorRepository
from features.connectors.application.ports.i_connector_registry import IConnectorRegistry
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent
from features.connectors.domain.connector_instance import ConnectorInstance
from shared.domain.enums import ConnectorStatus, ConnectorType
from shared.domain.exceptions import ValidationError, DuplicateEntityError
from features.connectors.application.connector_implementation import resolve_implementation


_log = logging.getLogger(__name__)
GENERIC_CONNECTOR_IMPLEMENTATION = "CUSTOM"


class RegisterConnector:
    """Da de alta un conector con sus credenciales cifradas y comprueba la conexión."""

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

    async def execute(
        self,
        organization_id: UUID,
        connector_type: str,
        connector_implementation: str,
        name: str,
        config: dict,
        requested_by: UUID,
    ) -> ConnectorInstance:
        is_generic = connector_implementation.upper() == GENERIC_CONNECTOR_IMPLEMENTATION
        existing = await self._connector_repo.list_by_organization(organization_id, active_only=False, skip=0, limit=1000)
        for c in existing:
            if c.connector_implementation == connector_implementation and not is_generic:
                raise DuplicateEntityError(f"Ya existe un conector {connector_implementation} en esta organización")

        if is_generic and connector_type not in {t.value for t in ConnectorType}:
            raise ValidationError(f"Tipo de conector '{connector_type}' no soportado")

        connector_id = uuid4()
        encrypted_credentials = self._credential_encryptor.encrypt(str(config), connector_id)

        initial_status = ConnectorStatus.ERROR
        connector_impl = resolve_implementation(self._connector_registry, connector_implementation)
        if connector_impl:
            if not is_generic:
                connector_type = connector_impl.get_connector_type()
            try:
                initial_status = ConnectorStatus.ACTIVO if await connector_impl.test_connection(config) else ConnectorStatus.ERROR
            except Exception:
                initial_status = ConnectorStatus.ERROR

        connector = ConnectorInstance(
            id=connector_id,
            organization_id=organization_id,
            connector_type=connector_type,
            connector_implementation=connector_implementation,
            name=name,
            encrypted_credentials=encrypted_credentials,
            status=initial_status,
        )
        saved = await self._connector_repo.save(connector)

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.CONNECTOR_CREATED,
            user_id=requested_by,
            organization_id=organization_id,
            resource_type="connector",
            resource_id=saved.id,
            details={"name": name, "type": connector_type},
        ))
        _log.info("Connector registered: org=%s type_len=%d", organization_id, len(connector_type))

        return saved
