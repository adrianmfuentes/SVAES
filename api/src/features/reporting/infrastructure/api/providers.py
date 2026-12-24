"""Casos de uso y puertos que consumen los routers de `reporting`; `bootstrap` rellena `app.state`."""
from fastapi import Request

from features.reporting.application.ports.i_export_service import IExportService
from features.reporting.application.ports.i_report_sources import (
    IReleaseSource,
    IResultSource,
    IVerificationResultLookup,
)


def get_export_service(request: Request) -> IExportService:
    return request.app.state.export_service()


def get_verification_result_lookup(request: Request) -> IVerificationResultLookup:
    return request.app.state.verification_result_lookup()


def get_release_repository(request: Request) -> IReleaseSource:
    return request.app.state.reporting_release_repository()


def get_verification_result_repository(request: Request) -> IResultSource:
    return request.app.state.reporting_result_repository()
