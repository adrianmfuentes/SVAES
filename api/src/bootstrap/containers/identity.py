from __future__ import annotations

from bootstrap.adapters.identity import ApiKeyValidator, OrganizationDirectory
from bootstrap.adapters.organizations import OrganizationProvisioner
from bootstrap.containers.organizations import transactional_provision_organization
from bootstrap.repositories import get_api_key_repository, get_custom_role_repository, get_organization_repository, get_user_membership_repository, get_user_repository
from functools import lru_cache

from features.identity.application.ports.i_access_request_repository import IAccessRequestRepository
from features.identity.application.ports.i_organization_directory import IOrganizationDirectory
from features.identity.application.ports.i_password_hasher import IPasswordHasher
from features.identity.application.access_requests.create_access_request import CreateAccessRequest
from features.identity.application.account.activate_account import ActivateAccount
from features.identity.application.account.change_password import ChangePassword
from features.identity.application.account.delete_user_account import DeleteUserAccount
from features.identity.application.account.disable_totp import DisableTotp
from features.identity.application.account.enable_totp import EnableTotp
from features.identity.application.account.get_account import GetAccount
from features.identity.application.account.list_user_organizations import ListUserOrganizations
from features.identity.application.account.request_password_reset import RequestPasswordReset
from features.identity.application.account.reset_password import ResetPassword
from features.identity.application.account.setup_totp import SetupTotp
from features.identity.application.account.switch_active_organization import SwitchActiveOrganization
from features.identity.application.account.update_display_name import UpdateDisplayName
from features.identity.application.api_keys.create_api_key import CreateApiKey
from features.identity.application.api_keys.list_api_keys import ListApiKeys
from features.identity.application.api_keys.revoke_api_key import RevokeApiKey
from features.identity.application.api_keys.validate_api_key import ValidateApiKey
from features.identity.application.authentication.authenticate_user import AuthenticateUser
from features.identity.application.authentication.logout_user import LogoutUser
from features.identity.application.authentication.refresh_access_token import RefreshAccessToken
from features.identity.application.authentication.verify_totp_login import VerifyTotpLogin
from features.identity.application.roles.create_role import CreateRole
from features.identity.application.roles.delete_role import DeleteRole
from features.identity.application.roles.list_roles import ListRoles
from features.identity.application.roles.update_role import UpdateRole
from features.identity.application.users.activate_user import ActivateUser
from features.identity.application.users.create_user import CreateUser
from features.identity.application.users.deactivate_user import DeactivateUser
from features.identity.application.users.invite_user import InviteUser
from features.identity.application.users.list_all_users import ListAllUsers
from features.identity.application.users.list_organization_users import ListOrganizationUsers
from features.identity.application.users.remove_user_from_organization import RemoveUserFromOrganization
from features.identity.application.users.update_global_role import UpdateGlobalRole
from features.identity.application.users.update_user_role import UpdateUserRole
from features.identity.infrastructure.gateways.jwt_handler import JwtHandler
from features.identity.infrastructure.gateways.password_hasher import BcryptPasswordHasher
from features.identity.infrastructure.gateways.totp import PyotpTotpService
from features.identity.infrastructure.gateways.totp import SvgQrRenderer
from features.identity.infrastructure.persistence.access_request_repository import SqlAccessRequestRepository
from features.identity.infrastructure.persistence.user_repository import SqlUserRepository
from shared.infrastructure.audit_db import get_audit_logger
from shared.infrastructure.config import Settings
from shared.infrastructure.config import get_settings
from shared.infrastructure.database.get_async_session import AsyncSessionLocal
from shared.infrastructure.smtp_mailer import email_service
from shared.infrastructure.sql_unit_of_work import SqlUnitOfWork
from shared.infrastructure.system_clock import SystemClock


def get_jwt_handler(settings: Settings) -> JwtHandler:
    return _jwt_for_configuration(
        settings.jwt_secret_key, settings.jwt_algorithm, settings.jwt_expire_minutes, settings.redis_url,
    )


@lru_cache(maxsize=1)
def _jwt_for_configuration(secret: str, algorithm: str, expiry_minutes: int, redis_url: str | None) -> JwtHandler:
    return JwtHandler(
        secret=secret,
        algorithm=algorithm,
        access_token_expire_minutes=expiry_minutes,
        refresh_token_expire_days=30,
        redis_url=redis_url,
    )


def close_jwt_handler(settings: Settings) -> None:
    get_jwt_handler(settings).close()
    _jwt_for_configuration.cache_clear()



def get_password_hasher() -> IPasswordHasher:
    return BcryptPasswordHasher()


def get_api_key_validator() -> ApiKeyValidator:
    return ApiKeyValidator(ValidateApiKey(get_api_key_repository(), api_key_pepper=get_settings().api_key_pepper))


def build_create_access_request() -> CreateAccessRequest:
    unit_of_work = SqlUnitOfWork(AsyncSessionLocal())
    return CreateAccessRequest(
        requests=SqlAccessRequestRepository(unit_of_work.session),
        users=SqlUserRepository(unit_of_work.session),
        organizations=OrganizationProvisioner(transactional_provision_organization(unit_of_work)),
        password_hasher=get_password_hasher(),
        mailer=email_service,
        clock=SystemClock(),
        unit_of_work=unit_of_work,
    )


def build_authenticate_user() -> AuthenticateUser:
    return AuthenticateUser(
        get_user_repository(),
        get_jwt_handler(get_settings()),
        get_password_hasher(),
        audit_logger=get_audit_logger(),
    )


def build_verify_totp_login() -> VerifyTotpLogin:
    return VerifyTotpLogin(
        get_user_repository(),
        get_jwt_handler(get_settings()),
        audit_logger=get_audit_logger(),
        totp_service=PyotpTotpService(),
    )


def build_refresh_access_token() -> RefreshAccessToken:
    return RefreshAccessToken(get_user_repository(), get_jwt_handler(get_settings()))


def build_logout_user() -> LogoutUser:
    return LogoutUser(
        get_user_repository(),
        get_jwt_handler(get_settings()),
        audit_logger=get_audit_logger(),
    )


def build_setup_totp() -> SetupTotp:
    return SetupTotp(
        get_user_repository(),
        totp_service=PyotpTotpService(),
        qr_renderer=SvgQrRenderer(),
    )


def build_enable_totp() -> EnableTotp:
    return EnableTotp(
        get_user_repository(),
        totp_service=PyotpTotpService(),
        audit_logger=get_audit_logger(),
    )


def build_disable_totp() -> DisableTotp:
    return DisableTotp(
        get_user_repository(),
        totp_service=PyotpTotpService(),
        audit_logger=get_audit_logger(),
    )


def build_get_account() -> GetAccount:
    return GetAccount(get_user_repository())


def build_update_display_name() -> UpdateDisplayName:
    return UpdateDisplayName(get_user_repository())


def build_change_password() -> ChangePassword:
    return ChangePassword(get_user_repository(), get_password_hasher())


def build_delete_user_account() -> DeleteUserAccount:
    return DeleteUserAccount(
        get_user_repository(),
        get_organization_directory(),
        get_password_hasher(),
        get_user_membership_repository(),
        audit_logger=get_audit_logger(),
    )


def build_list_user_organizations() -> ListUserOrganizations:
    return ListUserOrganizations(get_user_membership_repository())


def build_switch_active_organization() -> SwitchActiveOrganization:
    return SwitchActiveOrganization(
        get_user_repository(),
        get_user_membership_repository(),
        audit_logger=get_audit_logger(),
    )


def build_activate_account() -> ActivateAccount:
    return ActivateAccount(get_user_repository(), get_password_hasher(), SystemClock())


def build_request_password_reset() -> RequestPasswordReset:
    return RequestPasswordReset(get_user_repository(), email_service, SystemClock())


def build_reset_password() -> ResetPassword:
    return ResetPassword(get_user_repository(), get_password_hasher(), SystemClock())


def build_list_organization_users() -> ListOrganizationUsers:
    return ListOrganizationUsers(get_user_repository(), get_user_membership_repository())


def build_invite_user() -> InviteUser:
    return InviteUser(
        get_user_repository(),
        get_organization_directory(),
        get_password_hasher(),
        get_user_membership_repository(),
        audit_logger=get_audit_logger(),
    )


def build_update_user_role() -> UpdateUserRole:
    return UpdateUserRole(
        get_user_repository(),
        get_organization_directory(),
        get_user_membership_repository(),
        audit_logger=get_audit_logger(),
    )


def build_remove_user_from_organization() -> RemoveUserFromOrganization:
    return RemoveUserFromOrganization(
        get_user_repository(),
        get_organization_directory(),
        get_user_membership_repository(),
        audit_logger=get_audit_logger(),
    )


def build_create_user() -> CreateUser:
    return CreateUser(get_user_repository(), get_password_hasher())


def build_activate_user() -> ActivateUser:
    return ActivateUser(get_user_repository())


def build_deactivate_user() -> DeactivateUser:
    return DeactivateUser(get_user_repository(), audit_logger=get_audit_logger())


def build_update_global_role() -> UpdateGlobalRole:
    return UpdateGlobalRole(get_user_repository(), audit_logger=get_audit_logger())


def build_list_all_users() -> ListAllUsers:
    return ListAllUsers(get_user_repository())


def build_create_role() -> CreateRole:
    return CreateRole(get_custom_role_repository(), audit_logger=get_audit_logger())


def build_list_roles() -> ListRoles:
    return ListRoles(get_custom_role_repository())


def build_update_role() -> UpdateRole:
    return UpdateRole(get_custom_role_repository())


def build_delete_role() -> DeleteRole:
    return DeleteRole(get_custom_role_repository())


def build_create_api_key() -> CreateApiKey:
    return CreateApiKey(
        get_api_key_repository(),
        audit_logger=get_audit_logger(),
        api_key_pepper=get_settings().api_key_pepper,
    )


def build_list_api_keys() -> ListApiKeys:
    return ListApiKeys(get_api_key_repository())


def build_revoke_api_key() -> RevokeApiKey:
    return RevokeApiKey(get_api_key_repository(), audit_logger=get_audit_logger())


def get_access_request_repository() -> IAccessRequestRepository:
    return SqlAccessRequestRepository()


def get_organization_directory() -> IOrganizationDirectory:
    return OrganizationDirectory(get_organization_repository())
