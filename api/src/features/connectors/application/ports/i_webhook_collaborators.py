"""Colaboradores que un webhook de código necesita para crear y verificar una entrega."""
from dataclasses import dataclass
from typing import Optional, Protocol
from uuid import UUID

from shared.domain.enums import ArtifactType


@dataclass(frozen=True)
class WebhookProject:
    organization_id: UUID
    name: str
    profile_id: Optional[UUID]


@dataclass(frozen=True)
class WebhookOrganization:
    owner_id: Optional[UUID]


class IWebhookProjects(Protocol):
    async def get_by_id(self, project_id: UUID) -> Optional[WebhookProject]: ...


class IWebhookOrganizations(Protocol):
    async def get_by_id(self, organization_id: UUID) -> Optional[WebhookOrganization]: ...


class ICreatedRelease(Protocol):
    id: UUID


class IReleaseCreator(Protocol):
    async def create_release(
        self, name: str, version: str, project_id: UUID, user_id: UUID, description: str = ""
    ) -> ICreatedRelease: ...


class IArtifactImporter(Protocol):
    async def add_artifact(
        self,
        release_id: UUID,
        connector_instance_id: UUID,
        connector_implementation: str,
        artifact_type: ArtifactType,
        external_ref: str,
    ) -> object: ...


class IVerificationLauncher(Protocol):
    async def launch_verification(self, release_id: UUID, requested_by: UUID) -> str: ...
