import logging
from uuid import UUID
import os
import tempfile

from features.reporting.application.ports.i_report_sources import IProjectSource, IReleaseSource, IResultSource
from features.reporting.application.ports.i_report_renderers import ICsvExporter


_log = logging.getLogger(__name__)


class ExportProjectResultsToCsv:
    """Exporta a CSV los resultados de un proyecto."""

    def __init__(
        self,
        release_repository: IReleaseSource,
        verification_repository: IResultSource,
        project_repository: IProjectSource,
        csv_exporter: ICsvExporter,
    ) -> None:
        self._release_repo = release_repository
        self._verification_repo = verification_repository
        self._project_repo = project_repository
        self._csv_exporter = csv_exporter

    async def execute(self, project_id: UUID) -> str:
        project = await self._project_repo.get_by_id(project_id)
        if not project:
            raise ValueError(f"Proyecto no encontrado: {project_id}")

        releases = await self._release_repo.list_by_project(project_id)
        results  = []
        for release in releases:
            for ver in await self._verification_repo.find_by_release(release.id):
                results.append({
                    "release_id":       str(release.id),
                    "release_name":     release.name,
                    "release_version":  release.version,
                    "verification_id":  str(ver.id),
                    "verdict":          ver.verdict,
                    "executed_at":      ver.executed_at.isoformat() if ver.executed_at else "",
                })

        csv_path = os.path.join(
            tempfile.gettempdir(), f"project_{project_id}_results.csv"
        )
        await self._csv_exporter.export(csv_path, results)
        _log.info("CSV exported: project_id=%s path=%s count=%d", project_id, csv_path, len(results))
        return csv_path
