"""Respuestas HTTP de proyectos, releases y artefactos."""
from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from shared.infrastructure.http.schemas import ResponseModel

from shared.domain.enums import ReleaseStatus


class ProjectResponse(ResponseModel):
    id: str
    name: str
    description: Optional[str]
    organization_id: str
    profile_id: Optional[str]
    is_archived: bool
    created_at: Optional[str]


class ProjectArchiveResponse(ResponseModel):
    id: str
    name: str
    is_archived: bool


class ReleaseCreatedResponse(ResponseModel):
    id: UUID
    status: ReleaseStatus


class ReleaseSummary(ResponseModel):
    id: str
    name: str
    version: str
    status: Optional[str]
    verdict: str
    created_at: Optional[str]
    project_name: Optional[str]


class GlobalReleaseSummary(ResponseModel):
    id: str
    name: str
    verdict: str
    created_at: Optional[str]
    created_by: Optional[str]


class ArtifactResponse(ResponseModel):
    id: UUID
    release_id: UUID
    connector_instance_id: Optional[UUID]
    connector_implementation: str
    artifact_type: str
    external_ref: str
    description: str
    metadata: dict[str, Any]
    created_at: datetime


class ReleaseResponse(ResponseModel):
    id: UUID
    name: str
    project_id: UUID
    profile_id: Optional[UUID]
    version: str
    created_by: Optional[UUID]
    description: str
    status: ReleaseStatus
    artifacts: list[ArtifactResponse]
    created_at: datetime
    updated_at: datetime
    organization_id: Optional[UUID]
    organization_name: Optional[str]
    project_name: Optional[str]
    pending_task_id: Optional[str]
    previous_status: Optional[ReleaseStatus]


class ArtifactAddedResponse(ResponseModel):
    id: UUID


class ImportedArtifact(ResponseModel):
    id: str
    external_ref: str


class ArtifactImportResponse(ResponseModel):
    imported: list[ImportedArtifact]
    count: int
