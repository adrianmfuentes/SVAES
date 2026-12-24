"""Puertos de `reporting` sobre los repositorios de proyectos, entregas y verificación."""
from uuid import UUID

from features.projects_releases.application.ports.i_project_repository import IProjectRepository
from features.projects_releases.application.ports.i_release_repository import IReleaseRepository
from features.projects_releases.domain.release import Release
from features.reporting.application.ports.i_report_sources import (
    ReportedProject,
    ReportedRelease,
    ReportedResult,
)
from features.verification.application.ports.i_verification_result_repository import (
    IVerificationResultRepository,
)
from features.verification.domain.verification_result import VerificationResult
from features.verification.application.results.get_verification_result import GetVerificationResult
from features.verification.domain.verification_result import VerificationResult as StoredResult


def _release(release: Release) -> ReportedRelease:
    return ReportedRelease(id=release.id, name=release.name, version=release.version, status=release.status)


def _result(result: VerificationResult) -> ReportedResult:
    return ReportedResult(
        id=result.id,
        release_id=result.release_id,
        verdict=result.verdict,
        rule_results=result.rule_results,
        executed_at=result.executed_at,
        duration_ms=result.duration_ms,
    )


class ReportedProjects:
    def __init__(self, projects: IProjectRepository) -> None:
        self._projects = projects

    async def get_by_id(self, project_id: UUID) -> ReportedProject | None:
        project = await self._projects.get_by_id(project_id)
        return ReportedProject(id=project.id) if project else None


class ReportedReleases:
    def __init__(self, releases: IReleaseRepository) -> None:
        self._releases = releases

    async def get_by_id(self, release_id: UUID) -> ReportedRelease | None:
        release = await self._releases.get_by_id(release_id)
        return _release(release) if release else None

    async def list_by_project(self, project_id: UUID) -> list[ReportedRelease]:
        return [_release(r) for r in await self._releases.list_by_project(project_id)]

    async def list_by_organization(self, organization_id: UUID) -> list[ReportedRelease]:
        return [_release(r) for r in await self._releases.list_by_organization(organization_id)]


class ReportedResults:
    def __init__(self, results: IVerificationResultRepository) -> None:
        self._results = results

    async def find_by_id(self, result_id: UUID) -> ReportedResult | None:
        result = await self._results.find_by_id(result_id)
        return _result(result) if result else None

    async def find_by_release(self, release_id: UUID) -> list[ReportedResult]:
        return [_result(r) for r in await self._results.find_by_release(release_id)]


class VerificationResultLookup:
    """Puerto `IVerificationResultLookup` de `reporting`."""

    def __init__(self, get_result: GetVerificationResult) -> None:
        self._get_result = get_result

    async def get_verification_result(self, release_id: UUID, result_id: UUID) -> StoredResult | None:
        return await self._get_result.execute(release_id, result_id)
