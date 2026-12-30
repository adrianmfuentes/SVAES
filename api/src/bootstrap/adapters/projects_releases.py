"""Puertos de `projects_releases` sobre los repositorios de otras features."""
from uuid import UUID

from features.connectors.application.ports.i_connector_repository import IConnectorRepository
from features.identity.application.ports.i_user_repository import IUserRepository
from features.organizations.application.ports.i_organization_repository import IOrganizationRepository
from features.projects_releases.application.ports.i_connector_gateway import ConnectorRef
from features.projects_releases.application.ports.i_project_directories import (
    OwningOrganization,
    ProfileRef,
    ProjectViewer,
)
from features.verification.application.ports.i_profile_repository import IProfileRepository


class OwningOrganizations:
    def __init__(self, organizations: IOrganizationRepository) -> None:
        self._organizations = organizations

    async def get_by_id(self, organization_id: UUID) -> OwningOrganization | None:
        org = await self._organizations.get_by_id(organization_id)
        return OwningOrganization(id=org.id) if org else None

    async def list_all(
        self, active_only: bool = True, skip: int = 0, limit: int = 100
    ) -> list[OwningOrganization]:
        organizations = await self._organizations.list_all(active_only=active_only, skip=skip, limit=limit)
        return [OwningOrganization(id=org.id) for org in organizations]


class ProjectViewers:
    def __init__(self, users: IUserRepository) -> None:
        self._users = users

    async def get_by_id(self, user_id: UUID) -> ProjectViewer | None:
        user = await self._users.get_by_id(user_id)
        return ProjectViewer(role=user.role, organization_id=user.organization_id) if user else None


class VerificationProfiles:
    def __init__(self, profiles: IProfileRepository) -> None:
        self._profiles = profiles

    async def get_by_id(self, profile_id: UUID) -> ProfileRef | None:
        profile = await self._profiles.get_by_id(profile_id)
        return ProfileRef(id=profile.id) if profile else None


class ArtifactConnectors:
    def __init__(self, connectors: IConnectorRepository) -> None:
        self._connectors = connectors

    async def get_by_id(self, instance_id: UUID) -> ConnectorRef | None:
        connector = await self._connectors.get_by_id(instance_id)
        if not connector:
            return None
        return ConnectorRef(
            organization_id=connector.organization_id,
            connector_type=connector.connector_type,
            connector_implementation=connector.connector_implementation,
        )
