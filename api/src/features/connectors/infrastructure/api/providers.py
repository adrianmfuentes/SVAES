"""Casos de uso y puertos que consumen los routers de `connectors`; `bootstrap` rellena `app.state`."""
from fastapi import Request

from features.connectors.application.ports.i_connector_registry import IConnectorRegistry
from features.connectors.application.ports.i_connector_service import IConnectorService
from features.connectors.application.use_cases.handle_incoming_webhook import HandleIncomingWebhookUseCase


def get_connector_service(request: Request) -> IConnectorService:
    return request.app.state.connector_service()


def get_connector_registry(request: Request) -> IConnectorRegistry:
    return request.app.state.connector_registry()


def get_webhook_use_case(request: Request) -> HandleIncomingWebhookUseCase:
    return request.app.state.webhook_use_case()
