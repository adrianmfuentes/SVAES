"""Casos de uso y puertos que consumen los routers de `identity`; `bootstrap` rellena `app.state`."""
from fastapi import Depends, Request

from features.identity.application.ports.i_access_request_repository import IAccessRequestRepository
from features.identity.application.ports.i_organization_directory import IOrganizationDirectory
from features.identity.application.ports.i_token_issuer import ITokenIssuer
from features.identity.application.ports.i_user_membership_repository import IUserMembershipRepository
from features.identity.application.ports.i_user_repository import IUserRepository
from shared.infrastructure.config import Settings
from shared.infrastructure.http.providers import get_settings_dependency, use_case


provide_authenticate_user = use_case("authenticate_user")
provide_verify_totp_login = use_case("verify_totp_login")
provide_refresh_access_token = use_case("refresh_access_token")
provide_logout_user = use_case("logout_user")
provide_setup_totp = use_case("setup_totp")
provide_enable_totp = use_case("enable_totp")
provide_disable_totp = use_case("disable_totp")
provide_get_account = use_case("get_account")
provide_update_display_name = use_case("update_display_name")
provide_change_password = use_case("change_password")
provide_delete_user_account = use_case("delete_user_account")
provide_list_user_organizations = use_case("list_user_organizations")
provide_switch_active_organization = use_case("switch_active_organization")
provide_activate_account = use_case("activate_account")
provide_request_password_reset = use_case("request_password_reset")
provide_reset_password = use_case("reset_password")
provide_list_organization_users = use_case("list_organization_users")
provide_invite_user = use_case("invite_user")
provide_update_user_role = use_case("update_user_role")
provide_remove_user_from_organization = use_case("remove_user_from_organization")
provide_create_user = use_case("create_user")
provide_activate_user = use_case("activate_user")
provide_deactivate_user = use_case("deactivate_user")
provide_update_global_role = use_case("update_global_role")
provide_list_all_users = use_case("list_all_users")
provide_create_role = use_case("create_role")
provide_list_roles = use_case("list_roles")
provide_update_role = use_case("update_role")
provide_delete_role = use_case("delete_role")
provide_create_api_key = use_case("create_api_key")
provide_list_api_keys = use_case("list_api_keys")
provide_revoke_api_key = use_case("revoke_api_key")
provide_create_access_request = use_case("create_access_request")


def get_access_request_repository(request: Request) -> IAccessRequestRepository:
    return request.app.state.access_request_repository()


def get_user_repository(request: Request) -> IUserRepository:
    return request.app.state.user_repository()


def get_user_membership_repository(request: Request) -> IUserMembershipRepository:
    return request.app.state.user_membership_repository()


def get_organization_directory(request: Request) -> IOrganizationDirectory:
    return request.app.state.organization_directory()


def get_jwt_handler(
    request: Request,
    settings: Settings = Depends(get_settings_dependency),
) -> ITokenIssuer:
    return request.app.state.jwt_handler(settings)
