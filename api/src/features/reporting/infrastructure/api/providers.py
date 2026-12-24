"""Casos de uso y puertos que consumen los routers de `reporting`; `bootstrap` rellena `app.state`."""
from fastapi import Request

from features.reporting.application.ports.i_report_sources import (
    IReleaseSource,
    IResultSource,
    IVerificationResultLookup,
)
from shared.infrastructure.http.providers import use_case


provide_export_verification_to_pdf = use_case("export_verification_to_pdf")
provide_export_project_results_to_csv = use_case("export_project_results_to_csv")


def get_verification_result_lookup(request: Request) -> IVerificationResultLookup:
    return request.app.state.verification_result_lookup()


def get_release_repository(request: Request) -> IReleaseSource:
    return request.app.state.reporting_release_repository()


def get_verification_result_repository(request: Request) -> IResultSource:
    return request.app.state.reporting_result_repository()
