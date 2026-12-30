"""Lo que las entregas necesitan de los conectores."""
from dataclasses import dataclass
from typing import Optional, Protocol
from uuid import UUID


@dataclass(frozen=True)
class ConnectorRef:
    organization_id: UUID
    connector_type: str
    connector_implementation: str


class IConnectorDirectory(Protocol):
    async def get_by_id(self, instance_id: UUID) -> Optional[ConnectorRef]: ...


class ITypedConnector(Protocol):
    def get_connector_type(self) -> str: ...


class IConnectorTypes(Protocol):
    def get_by_implementation(self, impl_name: str) -> ITypedConnector:
        """Lanza KeyError si no hay conector para la implementación."""


class IArtifactRefVerifier(Protocol):
    async def verify_artifact_ref(
        self, connector_id: UUID, external_ref: str, organization_id: Optional[UUID] = None
    ) -> None: ...
