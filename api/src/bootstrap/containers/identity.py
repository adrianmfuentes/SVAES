from __future__ import annotations

from bootstrap.adapters.identity import OrganizationDirectory
from bootstrap.adapters.organizations import OrganizationProvisioner
from bootstrap.containers.organizations import transactional_provision_organization
from bootstrap.repositories import get_api_key_repository, get_custom_role_repository, get_organization_repository, get_user_membership_repository, get_user_repository
from functools import lru_cache

from features.identity.application.ports.i_access_request_repository import IAccessRequestRepository
from features.identity.application.ports.i_auth_service import IAuthService
from features.identity.application.ports.i_custom_role_service import ICustomRoleService
from features.identity.application.ports.i_organization_directory import IOrganizationDirectory
from features.identity.application.ports.i_password_hasher import IPasswordHasher
from features.identity.application.ports.i_user_service import IUserService
from features.identity.application.use_cases.account_recovery import ActivateAccount, RequestPasswordReset, ResetPassword
from features.identity.application.use_cases.auth_service import AuthService
from features.identity.application.use_cases.create_access_request import CreateAccessRequest
from features.identity.application.use_cases.custom_role_service import CustomRoleService
from features.identity.application.use_cases.manage_api_keys import ManageApiKeysUseCase
from features.identity.application.use_cases.user_service import UserService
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


def get_api_key_validator() -> ManageApiKeysUseCase:
    return ManageApiKeysUseCase(
        api_key_repository=get_api_key_repository(),
        audit_logger=get_audit_logger(),
        api_key_pepper=get_settings().api_key_pepper,
    )


def get_auth_service() -> IAuthService:
    jwt_handler = get_jwt_handler(get_settings())
    password_hasher = get_password_hasher()
    return AuthService(
        user_repository=get_user_repository(),
        token_service=jwt_handler,
        password_hasher=password_hasher,
        audit_logger=get_audit_logger(),
        totp_service=PyotpTotpService(),
        qr_renderer=SvgQrRenderer(),
    )


def get_create_access_request() -> CreateAccessRequest:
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


def get_user_service() -> IUserService:
    password_hasher = get_password_hasher()
    return UserService(
        user_repository=get_user_repository(),
        organization_repository=get_organization_directory(),
        password_hasher=password_hasher,
        user_membership_repository=get_user_membership_repository(),
        audit_logger=get_audit_logger(),
    )


def get_custom_role_service() -> ICustomRoleService:
    return CustomRoleService(custom_role_repository=get_custom_role_repository(), audit_logger=get_audit_logger())


def get_activate_account() -> ActivateAccount:
    return ActivateAccount(get_user_repository(), get_password_hasher(), SystemClock())


def get_password_reset_request() -> RequestPasswordReset:
    return RequestPasswordReset(get_user_repository(), email_service, SystemClock())


def get_reset_password() -> ResetPassword:
    return ResetPassword(get_user_repository(), get_password_hasher(), SystemClock())


def get_access_request_repository() -> IAccessRequestRepository:
    return SqlAccessRequestRepository()


def get_organization_directory() -> IOrganizationDirectory:
    return OrganizationDirectory(get_organization_repository())
