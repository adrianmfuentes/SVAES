"""Casos de uso y puertos que consumen los routers de `projects_releases`; `bootstrap` rellena `app.state`."""
from fastapi import Request

from features.projects_releases.application.ports.i_connector_gateway import IArtifactRefVerifier
from shared.infrastructure.http.providers import use_case


provide_create_project = use_case("create_project")
provide_list_accessible_projects = use_case("list_accessible_projects")
provide_list_projects = use_case("list_projects")
provide_get_project = use_case("get_project")
provide_update_project = use_case("update_project")
provide_archive_project = use_case("archive_project")
provide_unarchive_project = use_case("unarchive_project")
provide_create_release = use_case("create_release")
provide_get_release = use_case("get_release")
provide_list_releases = use_case("list_releases")
provide_update_release = use_case("update_release")
provide_change_release_status = use_case("change_release_status")
provide_delete_release = use_case("delete_release")
provide_list_organization_releases = use_case("list_organization_releases")
provide_restore_release = use_case("restore_release")
provide_list_artifacts = use_case("list_artifacts")
provide_add_artifact = use_case("add_artifact")
provide_remove_artifact = use_case("remove_artifact")


def get_artifact_ref_verifier(request: Request) -> IArtifactRefVerifier:
    return request.app.state.artifact_ref_verifier()
