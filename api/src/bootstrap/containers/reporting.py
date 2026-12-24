from __future__ import annotations

from bootstrap.adapters.reporting import VerificationResultLookup, ReportedProjects, ReportedReleases, ReportedResults
from bootstrap.containers.verification import build_get_verification_result
from bootstrap.repositories import get_project_repository, get_release_repository, get_verification_result_repository
from features.reporting.application.ports.i_report_sources import IReleaseSource, IResultSource
from features.reporting.application.exports.export_project_results_to_csv import ExportProjectResultsToCsv
from features.reporting.application.exports.export_verification_to_pdf import ExportVerificationToPdf
from features.reporting.infrastructure.gateways.csv_exporter import CsvExporter
from features.reporting.infrastructure.gateways.pdf_renderer import PdfRenderer


def build_export_verification_to_pdf() -> ExportVerificationToPdf:
    return ExportVerificationToPdf(get_release_source(), get_result_source(), PdfRenderer())


def build_export_project_results_to_csv() -> ExportProjectResultsToCsv:
    return ExportProjectResultsToCsv(
        get_release_source(), get_result_source(), ReportedProjects(get_project_repository()), CsvExporter(),
    )


def get_release_source() -> IReleaseSource:
    return ReportedReleases(get_release_repository())


def get_result_source() -> IResultSource:
    return ReportedResults(get_verification_result_repository())


def get_verification_result_lookup() -> VerificationResultLookup:
    return VerificationResultLookup(build_get_verification_result())
