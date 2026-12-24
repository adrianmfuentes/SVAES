"""Casos de uso y puertos que consumen los routers de `identity`; `bootstrap` rellena `app.state`."""
from fastapi import Depends, Request

from features.identity.application.ports.i_access_request_repository import IAccessRequestRepository
from features.identity.application.ports.i_api_key_repository import IAPIKeyRepository
from features.identity.application.ports.i_auth_service import IAuthService
from features.identity.application.ports.i_custom_role_service import ICustomRoleService
from features.identity.application.ports.i_organization_directory import IOrganizationDirectory
from features.identity.application.ports.i_token_service import ITokenService
from features.identity.application.ports.i_user_membership_repository import IUserMembershipRepository
from features.identity.application.ports.i_user_repository import IUserRepository
from features.identity.application.ports.i_user_service import IUserService
from features.identity.application.use_cases.account_recovery import ActivateAccount, RequestPasswordReset, ResetPassword
from features.identity.application.use_cases.create_access_request import CreateAccessRequest
from shared.infrastructure.config import Settings
from shared.infrastructure.http.providers import get_settings_dependency


def get_auth_service(request: Request) -> IAuthService:
    return request.app.state.auth_service()


def get_user_service(request: Request) -> IUserService:
    return request.app.state.user_service()


def get_custom_role_service(request: Request) -> ICustomRoleService:
    return request.app.state.custom_role_service()


def get_create_access_request(request: Request) -> CreateAccessRequest:
    return request.app.state.create_access_request()


def get_activate_account(request: Request) -> ActivateAccount:
    return request.app.state.activate_account()


def get_password_reset_request(request: Request) -> RequestPasswordReset:
    return request.app.state.password_reset_request()


def get_reset_password(request: Request) -> ResetPassword:
    return request.app.state.reset_password()


def get_access_request_repository(request: Request) -> IAccessRequestRepository:
    return request.app.state.access_request_repository()


def get_api_key_repository(request: Request) -> IAPIKeyRepository:
    return request.app.state.api_key_repository()


def get_user_repository(request: Request) -> IUserRepository:
    return request.app.state.user_repository()


def get_user_membership_repository(request: Request) -> IUserMembershipRepository:
    return request.app.state.user_membership_repository()


def get_organization_directory(request: Request) -> IOrganizationDirectory:
    return request.app.state.organization_directory()


def get_jwt_handler(
    request: Request,
    settings: Settings = Depends(get_settings_dependency),
) -> ITokenService:
    return request.app.state.jwt_handler(settings)
