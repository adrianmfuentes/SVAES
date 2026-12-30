"""Lo que la verificación necesita de los conectores para recuperar artefactos."""
from dataclasses import dataclass
from typing import Any, Dict, Optional, Protocol
from uuid import UUID


@dataclass(frozen=True)
class ConnectorRef:
    id: UUID
    name: str
    connector_type: str
    connector_implementation: str
    encrypted_credentials: bytes


class IConnectorDirectory(Protocol):
    async def get_by_id(self, instance_id: UUID) -> Optional[ConnectorRef]: ...


class IArtifactFetcher(Protocol):
    async def fetch_artifact(self, ref: str, config: Dict[str, Any]) -> Dict[str, Any]: ...


class IArtifactFetchers(Protocol):
    def get_by_implementation(self, impl_name: str) -> IArtifactFetcher: ...
