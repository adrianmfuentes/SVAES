"""Puertos de `connectors` sobre los repositorios de proyectos y organizaciones."""
from uuid import UUID

from features.connectors.application.ports.i_webhook_collaborators import (
    WebhookOrganization,
    WebhookProject,
)
from features.organizations.application.ports.i_organization_repository import IOrganizationRepository
from features.projects_releases.application.ports.i_project_repository import IProjectRepository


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
