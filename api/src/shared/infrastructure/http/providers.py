"""Providers de los puertos que usan los guards; `bootstrap` rellena `app.state`."""
from collections.abc import Callable
from typing import Any

from fastapi import Depends, Request

from shared.application.i_access_readers import (
    IApiKeyReader,
    IApiKeyValidator,
    IConnectorReader,
    ICustomRoleReader,
    IMembershipReader,
    INotificationChannelReader,
    IOrganizationReader,
    IProfileReader,
    IProjectReader,
    IReleaseReader,
    IRuleReader,
    ITokenDecoder,
    IUserReader,
)
from shared.infrastructure.config import Settings, get_settings


def use_case(name: str) -> Callable[[Request], Any]:
    """Provider del caso de uso que `bootstrap` publica como `app.state.<name>`."""
    def provider(request: Request) -> Any:
        return getattr(request.app.state, name)()

    provider.__name__ = f"provide_{name}"
    return provider


def get_settings_dependency() -> Settings:
    return get_settings()


def get_token_decoder(
    request: Request,
    settings: Settings = Depends(get_settings_dependency),
) -> ITokenDecoder:
    return request.app.state.jwt_handler(settings)


def get_api_key_validator(request: Request) -> IApiKeyValidator:
    return request.app.state.api_key_validator()


def get_authentication_users(request: Request) -> IUserReader:
    return request.app.state.user_repository()


def get_organization_reader(request: Request) -> IOrganizationReader:
    return request.app.state.organization_repository()


def get_membership_reader(request: Request) -> IMembershipReader:
    return request.app.state.user_membership_repository()


def get_project_reader(request: Request) -> IProjectReader:
    return request.app.state.project_repository()


def get_release_reader(request: Request) -> IReleaseReader:
    return request.app.state.release_repository()


def get_connector_reader(request: Request) -> IConnectorReader:
    return request.app.state.connector_repository()


def get_profile_reader(request: Request) -> IProfileReader:
    return request.app.state.profile_repository()


def get_rule_reader(request: Request) -> IRuleReader:
    return request.app.state.rule_repository()


def get_custom_role_reader(request: Request) -> ICustomRoleReader:
    return request.app.state.custom_role_repository()


def get_api_key_reader(request: Request) -> IApiKeyReader:
    return request.app.state.api_key_repository()


def get_notification_channel_reader(request: Request) -> INotificationChannelReader:
    return request.app.state.notification_repository()
