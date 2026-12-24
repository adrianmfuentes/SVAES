import logging
import ast
from typing import List, Optional
from uuid import UUID

from features.verification.application.ports.i_release_gateway import IReleaseGateway
from shared.application.i_credential_encryptor import ICredentialEncryptor
from features.verification.application.ports.i_connector_gateway import IArtifactFetchers, IConnectorDirectory


_log = logging.getLogger(__name__)


class FetchReleaseArtifacts:
    """Descarga los artefactos de una entrega desde sus conectores."""

    def __init__(
        self,
        release_repository: IReleaseGateway,
        connector_registry: IArtifactFetchers,
        connector_repository: Optional[IConnectorDirectory] = None,
        *,
        credential_encryptor: ICredentialEncryptor,
    ) -> None:
        self._release_repo = release_repository
        self._connector_registry = connector_registry
        self._connector_repo = connector_repository
        self._credential_encryptor = credential_encryptor

    async def execute(self, release_id: UUID) -> List[dict]:
        release = await self._release_repo.get_by_id(release_id)
        if not release or not release.artifacts:
            return []

        results = []
        for artifact in release.artifacts:
            try:
                connector_impl = self._connector_registry.get_by_implementation(artifact.connector_implementation)
                if not connector_impl:
                    continue

                config: dict = {}
                if self._connector_repo:
                    connector_instance = await self._connector_repo.get_by_id(artifact.connector_instance_id)
                    if connector_instance:
                        config = ast.literal_eval(
                            self._credential_encryptor.decrypt(
                                connector_instance.encrypted_credentials, connector_instance.id,
                            )
                        )

                data = await connector_impl.fetch_artifact(artifact.external_ref, config)
                results.append({
                    "artifact_id": str(artifact.id),
                    "type": artifact.artifact_type,
                    "external_ref": artifact.external_ref,
                    "connector_implementation": artifact.connector_implementation,
                    "data": data,
                })
            except Exception:
                _log.warning(
                    "fetch_artifacts_via_connectors: artifact %s failed (release=%s, impl=%s)",
                    artifact.id, release_id, artifact.connector_implementation,
                )
        return results
