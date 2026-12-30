from uuid import UUID

from features.projects_releases.application.ports.i_release_repository import IReleaseRepository
from features.projects_releases.domain.release import Release
from shared.domain.enums import ReleaseStatus
from shared.domain.exceptions import ValidationError


class ChangeReleaseStatus:
    """Cambia manualmente el estado de una entrega."""

    def __init__(self, release_repository: IReleaseRepository) -> None:
        self.release_repository = release_repository

    async def execute(self, release_id: UUID, status: ReleaseStatus) -> Release:
        current = await self.release_repository.get_by_id(release_id)
        if current and current.status == ReleaseStatus.EN_VERIFICACION:
            raise ValidationError("Cancela la verificación en curso antes de cambiar el estado.")
        release = await self.release_repository.update_status(release_id, status)
        if not release:
            raise ValidationError("No se encontró el release para actualizar su estado.")
        return release
