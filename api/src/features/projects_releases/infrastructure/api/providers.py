"""Casos de uso y puertos que consumen los routers de `projects_releases`; `bootstrap` rellena `app.state`."""
from fastapi import Request

from features.projects_releases.application.ports.i_artifact_service import IArtifactService
from features.projects_releases.application.ports.i_release_service import IReleaseService


def get_release_service(request: Request) -> IReleaseService:
    return request.app.state.release_service()


def get_artifact_service(request: Request) -> IArtifactService:
    return request.app.state.artifact_service()


def get_connector_service(request: Request):
    return request.app.state.connector_service()


def get_verification_service(request: Request):
    return request.app.state.verification_service()


def get_export_service(request: Request):
    return request.app.state.export_service()
