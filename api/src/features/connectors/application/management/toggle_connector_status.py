from uuid import UUID

from features.connectors.application.ports.i_connector_repository import IConnectorRepository
from features.connectors.domain.connector_instance import ConnectorInstance
from shared.domain.enums import ConnectorStatus
from shared.domain.exceptions import EntityNotFoundError


class ToggleConnectorStatus:
    """Activa o desactiva un conector."""

    def __init__(self, connector_repository: IConnectorRepository) -> None:
        self._connector_repo = connector_repository

    async def execute(
        self, connector_id: UUID, status: ConnectorStatus, requested_by: UUID
    ) -> ConnectorInstance:
        connector = await self._connector_repo.get_by_id(connector_id)
        if not connector:
            raise EntityNotFoundError(f"Conector no encontrado: {connector_id}")
        connector.status = status
        return await self._connector_repo.update(connector)
