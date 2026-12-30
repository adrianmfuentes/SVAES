"""Casos de uso y puertos que consumen los routers de `connectors`; `bootstrap` rellena `app.state`."""
from fastapi import Request

from features.connectors.application.ports.i_connector_registry import IConnectorRegistry
from shared.infrastructure.http.providers import use_case


provide_register_connector = use_case("register_connector")
provide_update_connector = use_case("update_connector")
provide_check_connector_connection = use_case("check_connector_connection")
provide_list_connectors = use_case("list_connectors")
provide_delete_connector = use_case("delete_connector")
provide_toggle_connector_status = use_case("toggle_connector_status")
provide_browse_connector_items = use_case("browse_connector_items")
provide_configure_webhook = use_case("configure_webhook")
provide_handle_incoming_webhook = use_case("handle_incoming_webhook")


def get_connector_registry(request: Request) -> IConnectorRegistry:
    return request.app.state.connector_registry()
