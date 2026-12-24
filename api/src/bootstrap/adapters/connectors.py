"""Puertos de `connectors` sobre proyectos y organizaciones, y puertos ajenos sobre `connectors`."""
from uuid import UUID

from features.connectors.application.browsing.verify_artifact_ref import VerifyArtifactRef
from features.connectors.application.ports.i_webhook_collaborators import (
    WebhookOrganization,
    WebhookProject,
)
from features.organizations.application.ports.i_organization_repository import IOrganizationRepository
from features.projects_releases.application.artifacts.add_artifact import AddArtifact
from features.projects_releases.application.ports.i_project_repository import IProjectRepository
from features.projects_releases.application.releases.create_release import CreateRelease
from features.projects_releases.domain.artifact import Artifact
from features.projects_releases.domain.release import Release
from features.verification.application.execution.launch_verification import LaunchVerification
from shared.domain.enums import ArtifactType


class WebhookProjects:
    def __init__(self, projects: IProjectRepository) -> None:
        self._projects = projects

    async def get_by_id(self, project_id: UUID) -> WebhookProject | None:
        project = await self._projects.get_by_id(project_id)
        if not project:
            return None
        return WebhookProject(
            organization_id=project.organization_id, name=project.name, profile_id=project.profile_id,
        )


class WebhookOrganizations:
    def __init__(self, organizations: IOrganizationRepository) -> None:
        self._organizations = organizations

    async def get_by_id(self, organization_id: UUID) -> WebhookOrganization | None:
        org = await self._organizations.get_by_id(organization_id)
        return WebhookOrganization(owner_id=org.owner_id) if org else None


class ArtifactRefVerifier:
    """Puerto `IArtifactRefVerifier` de `projects_releases`."""

    def __init__(self, verify: VerifyArtifactRef) -> None:
        self._verify = verify

    async def verify_artifact_ref(
        self, connector_id: UUID, external_ref: str, organization_id: UUID | None = None
    ) -> None:
        await self._verify.execute(connector_id, external_ref, organization_id)


class WebhookReleases:
    """Puerto `IReleaseCreator` de `connectors`."""

    def __init__(self, create: CreateRelease) -> None:
        self._create = create

    async def create_release(
        self, name: str, version: str, project_id: UUID, user_id: UUID, description: str = ""
    ) -> Release:
        return await self._create.execute(
            name=name, version=version, project_id=project_id, user_id=user_id, description=description,
        )


class WebhookArtifacts:
    """Puerto `IArtifactImporter` de `connectors`."""

    def __init__(self, add: AddArtifact) -> None:
        self._add = add

    async def add_artifact(
        self,
        release_id: UUID,
        connector_instance_id: UUID,
        connector_implementation: str,
        artifact_type: ArtifactType,
        external_ref: str,
    ) -> Artifact:
        return await self._add.execute(
            release_id=release_id,
            connector_instance_id=connector_instance_id,
            connector_implementation=connector_implementation,
            artifact_type=artifact_type,
            external_ref=external_ref,
        )


class WebhookVerifications:
    """Puerto `IVerificationLauncher` de `connectors`."""

    def __init__(self, launch: LaunchVerification) -> None:
        self._launch = launch

    async def launch_verification(self, release_id: UUID, requested_by: UUID) -> str:
        return await self._launch.execute(release_id=release_id, requested_by=requested_by)

