import logging
import ast
from typing import Optional
from uuid import UUID

from shared.application.safe_error import safe_exception_message as _redact_exc
from shared.application.i_credential_encryptor import ICredentialEncryptor
from features.connectors.application.ports.i_connector_repository import IConnectorRepository
from features.connectors.application.ports.i_connector_artifact_probe import IConnectorArtifactProbe
from features.connectors.application.ports.i_connector_registry import IConnectorRegistry
from shared.domain.enums import ConnectorStatus
from shared.domain.exceptions import EntityNotFoundError, ValidationError
from features.connectors.application.connector_implementation import resolve_implementation


_log = logging.getLogger(__name__)


class VerifyArtifactRef:
    """Comprueba que una referencia externa existe en el conector."""

    def __init__(
        self,
        connector_repository: IConnectorRepository,
        connector_registry: IConnectorRegistry,
        *,
        credential_encryptor: ICredentialEncryptor,
        artifact_probe: IConnectorArtifactProbe,
    ) -> None:
        self._connector_repo = connector_repository
        self._connector_registry = connector_registry
        self._credential_encryptor = credential_encryptor
        self._artifact_probe = artifact_probe

    async def execute(
        self, connector_id: UUID, external_ref: str, organization_id: Optional[UUID] = None
    ) -> None:
        connector = await self._connector_repo.get_by_id(connector_id)
        if not connector:
            raise EntityNotFoundError(f"Conector no encontrado: {connector_id}")

        if organization_id is not None and connector.organization_id != organization_id:
            raise ValidationError(f"Conector {connector_id} no pertenece a la organización de esta release")

        connector_impl = resolve_implementation(self._connector_registry, connector.connector_implementation)

        try:
            config = ast.literal_eval(
                self._credential_encryptor.decrypt(connector.encrypted_credentials, connector.id)
            )
        except Exception as exc:
            _log.error("verify_ref: credential decrypt failed connector_id=%s: %s", connector_id, exc)
            return

        try:
            exists = await self._artifact_probe.exists(connector_impl, external_ref, config)
        except Exception as exc:
            _log.warning(
                "verify_ref: could not verify for connector_id=%s (connectivity issue): %s",
                connector_id, _redact_exc(exc),
            )
            return

        if not exists and connector.status == ConnectorStatus.ACTIVO:
            raise ValidationError(
                f"La referencia externa '{external_ref}' no existe en el conector '{connector.connector_implementation}'. "
                "Verifique que el identificador es correcto y que las credenciales tienen acceso."
            )
