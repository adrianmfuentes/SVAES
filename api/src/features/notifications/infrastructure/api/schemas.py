"""Respuestas HTTP de notificaciones."""
from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from shared.infrastructure.http.schemas import ResponseModel


class ChannelTypesResponse(ResponseModel):
    channel_types: list[str]
    config_schemas: dict[str, Any]


class DeliveryResponse(ResponseModel):
    delivered: bool


class ChannelStatus(ResponseModel):
    id: Optional[str]
    organization_id: str
    channel_type: str
    enabled: bool
    config_data: dict[str, Any]
    configured: bool
    created_at: Optional[str]
    updated_at: Optional[str]


class ChannelCreatedResponse(ResponseModel):
    id: str
    type: str
    enabled: bool


class ChannelResponse(ResponseModel):
    id: UUID
    organization_id: UUID
    channel_type: str
    enabled: bool
    config_data: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class PreferencesResponse(ResponseModel):
    release_validated: bool
    release_invalidated: bool
    release_pending_reminder: bool
    weekly_digest: bool


class SubscriptionResponse(ResponseModel):
    id: str
    user_id: str
    event_type: str
    enabled: bool
    created_at: str
