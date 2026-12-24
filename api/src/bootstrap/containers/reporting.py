from __future__ import annotations

from bootstrap.adapters.reporting import ReportedProjects, ReportedReleases, ReportedResults
from bootstrap.repositories import get_project_repository, get_release_repository, get_verification_result_repository
from features.reporting.application.ports.i_export_service import IExportService
from features.reporting.application.ports.i_report_sources import IReleaseSource, IResultSource
from features.reporting.application.use_cases.export_service import ExportService
from features.reporting.infrastructure.gateways.csv_exporter import CsvExporter
from features.reporting.infrastructure.gateways.pdf_renderer import PdfRenderer


def get_export_service() -> IExportService:
    return ExportService(
        release_repository=get_release_source(),
        verification_repository=get_result_source(),
        project_repository=ReportedProjects(get_project_repository()),
        pdf_renderer=PdfRenderer(),
        csv_exporter=CsvExporter(),
    )


def get_release_source() -> IReleaseSource:
    return ReportedReleases(get_release_repository())


def get_result_source() -> IResultSource:
    return ReportedResults(get_verification_result_repository())
