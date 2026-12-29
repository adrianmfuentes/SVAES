from typing import List
from uuid import UUID

from features.projects_releases.application.ports.i_artifact_repository import IArtifactRepository
from features.projects_releases.application.ports.i_release_repository import IReleaseRepository
from features.projects_releases.domain.artifact import Artifact
from shared.domain.exceptions import ValidationError
from features.projects_releases.application.artifacts.messages import RELEASE_NOT_FOUND


class ListArtifacts:
    """Lista los artefactos de una entrega."""

    def __init__(self, artifact_repository: IArtifactRepository, release_repository: IReleaseRepository) -> None:
        self._artifact_repo = artifact_repository
        self._release_repo = release_repository

    async def execute(self, release_id: UUID, skip: int = 0, limit: int = 100) -> List[Artifact]:
        release = await self._release_repo.get_by_id(release_id)
        if not release:
            raise ValidationError(RELEASE_NOT_FOUND)
        return await self._artifact_repo.find_by_release(release_id, skip, limit)
