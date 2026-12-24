from typing import Optional
from uuid import UUID

from features.projects_releases.application.ports.i_release_repository import IReleaseRepository
from features.projects_releases.domain.release import FROZEN_STATUSES, VERDICT_STATUSES, Release
from shared.domain.enums import ReleaseStatus
from shared.domain.exceptions import ValidationError
from features.projects_releases.domain.release import is_valid_semver


class UpdateRelease:
    """Modifica una entrega; cambiar la versión descarta el veredicto."""

    def __init__(self, release_repository: IReleaseRepository) -> None:
        self.release_repository = release_repository

    async def execute(
        self,
        release_id: UUID,
        name: Optional[str] = None,
        version: Optional[str] = None,
        description: Optional[str] = None,
        status: Optional[ReleaseStatus] = None,
    ) -> Release:
        release = await self.release_repository.get_by_id(release_id)
        if not release:
            raise ValidationError("No se encontró el release para actualizar.")
        if release.status in FROZEN_STATUSES:
            raise ValidationError("No se puede modificar una release en verificación o archivada.")
        if version is not None:
            if not is_valid_semver(version):
                raise ValidationError("La versión debe cumplir SemVer 2.0.0")
            if version != str(release.version) and release.status in VERDICT_STATUSES:
                release.status = ReleaseStatus.PENDIENTE
            release.version = version
        if name is not None:
            release.name = name
        if description is not None:
            release.description = description
        if status is not None:
            _MANUAL_ALLOWED = {ReleaseStatus.BORRADOR, ReleaseStatus.PENDIENTE, ReleaseStatus.ARCHIVADA}
            if status not in _MANUAL_ALLOWED:
                raise ValidationError(
                    f"El estado '{status.value}' solo puede ser asignado por el motor de verificación."
                )
            release.status = status
        await self.release_repository.update(release)
        return release
