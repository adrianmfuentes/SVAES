from features.projects_releases.application.ports.i_release_repository import IReleaseRepository
from features.projects_releases.domain.release import VERDICT_STATUSES, Release
from shared.domain.enums import ReleaseStatus


async def discard_verdict(releases: IReleaseRepository, release: Release) -> None:
    """Un cambio de artefactos invalida el veredicto anterior."""
    if release.status in VERDICT_STATUSES:
        await releases.update_status(release.id, ReleaseStatus.PENDIENTE)
