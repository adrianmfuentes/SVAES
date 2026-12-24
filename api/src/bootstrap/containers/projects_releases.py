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
from features.projects_releases.application.artifacts.add_artifact import AddArtifact
from features.projects_releases.application.artifacts.list_artifacts import ListArtifacts
from features.projects_releases.application.artifacts.remove_artifact import RemoveArtifact
from features.projects_releases.application.projects.archive_project import ArchiveProject
from features.projects_releases.application.projects.create_project import CreateProject
from features.projects_releases.application.projects.get_project import GetProject
from features.projects_releases.application.projects.list_accessible_projects import ListAccessibleProjects
from features.projects_releases.application.projects.list_projects import ListProjects
from features.projects_releases.application.projects.unarchive_project import UnarchiveProject
from features.projects_releases.application.projects.update_project import UpdateProject
from features.projects_releases.application.releases.change_release_status import ChangeReleaseStatus
from features.projects_releases.application.releases.create_release import CreateRelease
from features.projects_releases.application.releases.delete_release import DeleteRelease
from features.projects_releases.application.releases.get_release import GetRelease
from features.projects_releases.application.releases.list_organization_releases import ListOrganizationReleases
from features.projects_releases.application.releases.list_releases import ListReleases
from features.projects_releases.application.releases.restore_release import RestoreRelease
from features.projects_releases.application.releases.update_release import UpdateRelease
from shared.infrastructure.audit_db import get_audit_logger


def build_create_project() -> CreateProject:
    return CreateProject(get_project_repository(), OwningOrganizations(get_organization_repository()))


def build_list_accessible_projects() -> ListAccessibleProjects:
    return ListAccessibleProjects(
        get_project_repository(),
        OwningOrganizations(get_organization_repository()),
        ProjectViewers(get_user_repository()),
    )


def build_list_projects() -> ListProjects:
    return ListProjects(get_project_repository())


def build_get_project() -> GetProject:
    return GetProject(get_project_repository())


def build_update_project() -> UpdateProject:
    return UpdateProject(
        get_project_repository(),
        profile_repository=VerificationProfiles(get_profile_repository()),
        audit_logger=get_audit_logger(),
    )


def build_archive_project() -> ArchiveProject:
    return ArchiveProject(get_project_repository(), audit_logger=get_audit_logger())


def build_unarchive_project() -> UnarchiveProject:
    return UnarchiveProject(get_project_repository(), audit_logger=get_audit_logger())


def build_create_release() -> CreateRelease:
    return CreateRelease(
        get_release_repository(),
        get_project_repository(),
        VerificationProfiles(get_profile_repository()),
        audit_logger=get_audit_logger(),
    )


def build_get_release() -> GetRelease:
    return GetRelease(get_release_repository())


def build_list_releases() -> ListReleases:
    return ListReleases(get_release_repository())


def build_update_release() -> UpdateRelease:
    return UpdateRelease(get_release_repository())


def build_change_release_status() -> ChangeReleaseStatus:
    return ChangeReleaseStatus(get_release_repository())


def build_delete_release() -> DeleteRelease:
    return DeleteRelease(get_release_repository())


def build_list_organization_releases() -> ListOrganizationReleases:
    return ListOrganizationReleases(get_release_repository())


def build_restore_release() -> RestoreRelease:
    return RestoreRelease(get_release_repository())


def build_list_artifacts() -> ListArtifacts:
    return ListArtifacts(get_artifact_repository(), get_release_repository())


def build_add_artifact() -> AddArtifact:
    return AddArtifact(
        get_artifact_repository(),
        get_release_repository(),
        ArtifactConnectors(get_connector_repository()),
        get_connector_registry(),
    )


def build_remove_artifact() -> RemoveArtifact:
    return RemoveArtifact(get_artifact_repository(), get_release_repository())
