from typing import List
from uuid import UUID

from features.connectors.application.ports.i_connector_repository import IConnectorRepository
from features.connectors.domain.connector_instance import ConnectorInstance


class ListConnectors:
    """Lista los conectores de una organización."""

    def __init__(self, connector_repository: IConnectorRepository) -> None:
        self._connector_repo = connector_repository

    async def execute(
        self,
        organization_id: UUID,
        active_only: bool = True,
        skip: int = 0,
        limit: int = 50,
    ) -> List[ConnectorInstance]:
        return await self._connector_repo.list_by_organization(
            organization_id, active_only=active_only, skip=skip, limit=limit
        )
