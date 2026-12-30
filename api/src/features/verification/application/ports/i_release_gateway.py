"""La entrega tal como la ve el motor de verificación, y las operaciones que hace sobre ella."""
from dataclasses import dataclass, field
from typing import List, Optional, Protocol
from uuid import UUID

from shared.domain.enums import ReleaseStatus


@dataclass(frozen=True)
class VerifiableArtifact:
    id: UUID
    artifact_type: str
    external_ref: str
    connector_implementation: str
    connector_instance_id: UUID


@dataclass(frozen=True)
class VerifiableRelease:
    id: UUID
    name: str
    version: str
    status: ReleaseStatus
    profile_id: UUID
    created_by: UUID
    artifacts: List[VerifiableArtifact] = field(default_factory=list)
    organization_id: Optional[UUID] = None
    project_name: Optional[str] = None
    pending_task_id: Optional[str] = None
    previous_status: Optional[ReleaseStatus] = None


class IReleaseGateway(Protocol):
    async def get_by_id(self, release_id: UUID) -> Optional[VerifiableRelease]: ...

    async def list_by_profile(
        self, profile_id: UUID, statuses: List[ReleaseStatus]
    ) -> List[VerifiableRelease]: ...

    async def update_status(self, release_id: UUID, status: ReleaseStatus) -> object: ...

    async def update_pending_task(
        self, release_id: UUID, task_id: Optional[str], previous_status: Optional[ReleaseStatus]
    ) -> None: ...

    async def complete_verification(
        self, release_id: UUID, task_id: str, status: ReleaseStatus
    ) -> bool: ...
