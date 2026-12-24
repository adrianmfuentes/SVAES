from __future__ import annotations

from bootstrap.adapters.projects_releases import (
    ArtifactConnectors,
    OwningOrganizations,
    ProjectViewers,
    VerificationProfiles,
)
from bootstrap.repositories import (
    get_artifact_repository,
    get_connector_registry,
    get_connector_repository,
    get_organization_repository,
    get_profile_repository,
    get_project_repository,
    get_release_repository,
    get_user_repository,
)
from features.projects_releases.application.ports.i_artifact_service import IArtifactService
from features.projects_releases.application.ports.i_project_service import IProjectService
from features.projects_releases.application.ports.i_release_service import IReleaseService
from features.projects_releases.application.use_cases.artifact_service import ArtifactService
from features.projects_releases.application.use_cases.project_service import ProjectService
from features.projects_releases.application.use_cases.release_service import CreateReleaseUseCase
from shared.infrastructure.audit_db import get_audit_logger


def get_release_service() -> IReleaseService:
    return CreateReleaseUseCase(
        release_repository=get_release_repository(),
        project_repository=get_project_repository(),
        profile_repository=VerificationProfiles(get_profile_repository()),
        audit_logger=get_audit_logger(),
    )


def get_artifact_service() -> IArtifactService:
    return ArtifactService(
        artifact_repository=get_artifact_repository(),
        release_repository=get_release_repository(),
        connector_repository=ArtifactConnectors(get_connector_repository()),
        connector_registry=get_connector_registry(),
    )


def get_project_service() -> IProjectService:
    return ProjectService(
        project_repository=get_project_repository(),
        organization_repository=OwningOrganizations(get_organization_repository()),
        user_repository=ProjectViewers(get_user_repository()),
        profile_repository=VerificationProfiles(get_profile_repository()),
        audit_logger=get_audit_logger(),
    )
