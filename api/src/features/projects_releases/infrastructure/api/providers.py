"""Casos de uso y puertos que consumen los routers de `projects_releases`; `bootstrap` rellena `app.state`."""
from fastapi import Request

from features.projects_releases.application.ports.i_artifact_service import IArtifactService
from features.projects_releases.application.ports.i_connector_gateway import IArtifactRefVerifier
from features.projects_releases.application.ports.i_project_service import IProjectService
from features.projects_releases.application.ports.i_release_service import IReleaseService


def get_release_service(request: Request) -> IReleaseService:
    return request.app.state.release_service()


def get_artifact_service(request: Request) -> IArtifactService:
    return request.app.state.artifact_service()


def get_artifact_ref_verifier(request: Request) -> IArtifactRefVerifier:
    return request.app.state.artifact_ref_verifier()


def get_project_service(request: Request) -> IProjectService:
    return request.app.state.project_service()
