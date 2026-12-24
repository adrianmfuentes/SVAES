import logging
from uuid import UUID

from features.projects_releases.application.ports.i_release_repository import IReleaseRepository
from shared.domain.enums import ReleaseStatus
from shared.domain.exceptions import ValidationError


_log = logging.getLogger(__name__)


class RestoreRelease:
    """Recupera una entrega archivada."""

    def __init__(self, release_repository: IReleaseRepository) -> None:
        self.release_repository = release_repository

    async def execute(self, release_id: UUID) -> None:
        release = await self.release_repository.get_by_id(release_id)
        if not release:
            raise ValidationError("No se encontró el release para restaurar.")
        if release.status != ReleaseStatus.ARCHIVADA:
            raise ValidationError("Solo se pueden restaurar releases archivadas.")
        release.status = ReleaseStatus.BORRADOR
        await self.release_repository.update(release)
        _log.info("Release restored: id=%s", release_id)
