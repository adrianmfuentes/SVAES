"""Respuestas HTTP de conectores."""
from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from shared.infrastructure.http.schemas import ResponseModel


class ConnectorImplementation(ResponseModel):
    implementation: str
    type: str
    metadata: Any
    config_schema: Any


class ConnectorTypesResponse(ResponseModel):
    implementations: list[ConnectorImplementation]
    by_type: dict[str, Any]


class ConnectorStateResponse(ResponseModel):
    id: str
    name: str
    connector_type: str
    status: str
    last_tested_at: Optional[str]


class ConnectorSummary(ConnectorStateResponse):
    connector_implementation: str
    created_at: str
    webhook_enabled: bool


class WebhookConfigResponse(ResponseModel):
    id: str
    webhook_enabled: bool
    webhook_path: str
    webhook_secret: Optional[str]


class WebhookReceivedResponse(ResponseModel):
    release_id: Optional[str]
