"""Respuestas HTTP de verificación, perfiles y plantillas."""
from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from shared.infrastructure.http.schemas import ResponseModel

from shared.domain.enums import VerdictType


class VerificationLaunchedResponse(ResponseModel):
    task_id: str
    status: str


class CancellationResponse(ResponseModel):
    cancelled: bool


class ProfileSummary(ResponseModel):
    id: str
    name: str
    description: Optional[str]
    is_default: bool
    is_system: bool
    rules_count: int
    schedule: Any
    schedule_last_run_at: Optional[str]


class ProfileCreatedResponse(ResponseModel):
    id: str
    name: str
    is_default: bool


class ProfileUpdatedResponse(ProfileCreatedResponse):
    schedule: Any


class ProfileRule(ResponseModel):
    id: str
    rule_template: str
    severity: str
    connector_instance_id: Optional[str]
    params: Any
    display_order: Optional[int]
    is_active: bool
    connector_types: list[str]
    connector_types_mode: str


class ProfileDetailResponse(ResponseModel):
    id: str
    name: str
    description: Optional[str]
    is_default: bool
    is_system: bool
    schedule: Any
    schedule_last_run_at: Optional[str]
    rules: list[ProfileRule]


class RuleCreatedResponse(ResponseModel):
    id: str
    rule_template: str


class RuleStateResponse(ResponseModel):
    id: str
    is_active: bool


class VerificationResultResponse(ResponseModel):
    id: UUID
    release_id: UUID
    verdict: VerdictType
    rule_results: list[Any]
    summary: dict[str, Any]
    profile_snapshot: dict[str, Any]
    duration_ms: Optional[int]
    executed_at: datetime


class TemplateResponse(ResponseModel):
    id: UUID
    organization_id: UUID
    name: str
    description: Optional[str]
    profile_id: Optional[UUID]
    created_by: Optional[UUID]
    project_name_template: Optional[str]
    is_archived: bool
    created_at: datetime
    updated_at: datetime
