from __future__ import annotations

from bootstrap.repositories import get_artifact_repository, get_connector_registry, get_connector_repository, get_profile_repository, get_project_repository, get_release_repository
from features.projects_releases.application.ports.i_artifact_service import IArtifactService
from features.projects_releases.application.ports.i_release_service import IReleaseService
from features.projects_releases.application.use_cases.artifact_service import ArtifactService
from features.projects_releases.application.use_cases.release_service import CreateReleaseUseCase
from shared.infrastructure.audit_db import get_audit_logger


def get_release_service() -> IReleaseService:
    return CreateReleaseUseCase(
        release_repository=get_release_repository(),
        project_repository=get_project_repository(),
        profile_repository=get_profile_repository(),
        audit_logger=get_audit_logger(),
    )


def get_artifact_service() -> IArtifactService:
    return ArtifactService(
        artifact_repository=get_artifact_repository(),
        release_repository=get_release_repository(),
        connector_repository=get_connector_repository(),
        connector_registry=get_connector_registry(),
    )
