"""Respuestas HTTP de organizaciones."""
from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from shared.infrastructure.http.schemas import ResponseModel


class MeResponse(ResponseModel):
    user_id: str
    organization_id: Optional[str]
    role: str
    auth_via_api_key: bool


class OrganizationResponse(ResponseModel):
    id: UUID
    name: str
    slug: str
    owner_id: Optional[UUID]
    is_active: bool
    created_at: datetime
    updated_at: datetime


class OrganizationCreatedResponse(ResponseModel):
    id: str
    name: str
    slug: str


class OrganizationDetailResponse(OrganizationCreatedResponse):
    owner_id: Optional[str]
    is_active: bool
    created_at: Optional[str]


class OrganizationStateResponse(ResponseModel):
    id: str
    name: str
    is_active: bool


class OrganizationOwnerResponse(ResponseModel):
    id: str
    name: str
    owner_id: Optional[str]
