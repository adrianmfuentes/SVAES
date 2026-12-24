import logging
import ast
import re
from typing import List
from uuid import UUID

from shared.application.safe_error import safe_exception_message as _redact_exc
from shared.application.i_credential_encryptor import ICredentialEncryptor
from features.connectors.application.ports.i_connector_repository import IConnectorRepository
from features.connectors.application.ports.i_connector_registry import IConnectorRegistry
from shared.domain.exceptions import EntityNotFoundError
from features.connectors.application.connector_implementation import resolve_implementation
from features.connectors.application.browsing.browse_items import normalize_browse_items


_log = logging.getLogger(__name__)


class BrowseConnectorItems:
    """Busca elementos en el sistema externo de un conector."""

    def __init__(
        self,
        connector_repository: IConnectorRepository,
        connector_registry: IConnectorRegistry,
        *,
        credential_encryptor: ICredentialEncryptor,
    ) -> None:
        self._connector_repo = connector_repository
        self._connector_registry = connector_registry
        self._credential_encryptor = credential_encryptor

    async def execute(
        self, connector_id: UUID, query: str = ""
    ) -> List[dict]:
        from shared.domain.exceptions import ConnectorConnectionFailedError
        connector = await self._connector_repo.get_by_id(connector_id)
        if not connector:
            raise EntityNotFoundError(f"Conector no encontrado: {connector_id}")

        connector_impl = resolve_implementation(self._connector_registry, connector.connector_implementation)

        try:
            config = ast.literal_eval(
                self._credential_encryptor.decrypt(connector.encrypted_credentials, connector.id)
            )
        except Exception as exc:
            _log.error("browse: credential decrypt failed connector_id=%s: %s", connector_id, exc)
            raise ConnectorConnectionFailedError(
                f"No se pudieron descifrar las credenciales del conector: {connector_id}"
            ) from exc

        filter_params: dict = {}
        if query:
            impl_upper = connector.connector_implementation.upper()
            escaped = query.replace('"', '\\"')
            if impl_upper in ("JIRA", "JIRA_SM"):
                key_clause = ""
                if re.match(r"^[A-Za-z]\w+-\d+$", query.strip()):
                    key_clause = f'key = "{query.strip().upper()}" OR '
                filter_params["jql"] = (
                    f'{key_clause}text ~ "{escaped}" OR fixVersion = "{escaped}" ORDER BY updated DESC'
                )
            elif impl_upper == "CONFLUENCE":
                filter_params["cql"] = f'text ~ "{escaped}" order by lastmodified desc'
            elif impl_upper in ("GITLAB", "GITHUB", "GITEA", "BITBUCKET"):
                filter_params["search"] = query
            elif impl_upper in ("CLICKUP", "PLANE", "TAIGA"):
                filter_params["query_text"] = query
            else:
                filter_params["query"] = query

        try:
            raw_items = await connector_impl.list_artifacts(filter_params, config)
        except Exception as exc:
            _log.warning(
                "browse: list_artifacts failed connector_id=%s: %s",
                connector_id, _redact_exc(exc),
            )
            raise ConnectorConnectionFailedError(
                f"Error al listar elementos del conector: {connector_id}"
            ) from exc

        try:
            return normalize_browse_items(raw_items, connector.connector_implementation, config)
        except Exception as exc:
            _log.warning(
                "browse: normalization failed connector_id=%s: %s",
                connector_id, exc,
            )
            raise ConnectorConnectionFailedError(
                f"Error al normalizar elementos del conector: {connector_id}"
            ) from exc
