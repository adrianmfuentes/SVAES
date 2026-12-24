from uuid import UUID

from features.projects_releases.application.ports.i_artifact_repository import IArtifactRepository
from features.projects_releases.application.ports.i_release_repository import IReleaseRepository
from features.projects_releases.domain.release import FROZEN_STATUSES
from shared.domain.exceptions import ValidationError
from features.projects_releases.application.artifacts.messages import RELEASE_NOT_FOUND, RELEASE_FROZEN
from features.projects_releases.application.artifacts.discard_verdict import discard_verdict


class RemoveArtifact:
    """Quita un artefacto de una entrega."""

    def __init__(self, artifact_repository: IArtifactRepository, release_repository: IReleaseRepository) -> None:
        self._artifact_repo = artifact_repository
        self._release_repo = release_repository

    async def execute(self, release_id: UUID, artifact_id: UUID) -> None:
        release = await self._release_repo.get_by_id(release_id)
        if not release:
            raise ValidationError(RELEASE_NOT_FOUND)

        if release.status in FROZEN_STATUSES:
            raise ValidationError(RELEASE_FROZEN)
        artifact = await self._artifact_repo.find_by_id(artifact_id)
        if not artifact:
            raise ValidationError("Artifact no encontrado")

        if artifact.release_id != release_id:
            raise ValidationError("Artifact no pertenece a esta release")

        await self._artifact_repo.delete(artifact_id)
        await discard_verdict(self._release_repo, release)
