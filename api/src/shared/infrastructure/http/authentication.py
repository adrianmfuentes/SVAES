"""Autenticación HTTP (JWT y API key) contra los puertos de `shared`."""
from __future__ import annotations

from dataclasses import dataclass
from fastapi import Depends
from fastapi import HTTPException
from fastapi import Request
from fastapi import status
from fastapi.security import APIKeyHeader
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.security import HTTPBearer
from shared.application.i_access_readers import (
    IApiKeyValidator,
    IMembershipReader,
    IOrganizationReader,
    ITokenDecoder,
    IUserReader,
)
from shared.domain.enums import UserRole
from shared.infrastructure.http.providers import (
    get_api_key_validator,
    get_authentication_users,
    get_membership_reader,
    get_organization_reader,
    get_token_decoder,
)
from typing import Optional
from uuid import UUID


_bearer = HTTPBearer(auto_error=False)


_INVALID_TOKEN = "Token inválido"


_API_KEY_HDR = "X-API-Key"
# Solo declara el esquema en OpenAPI; la clave se lee de la petición.
_api_key_scheme = APIKeyHeader(name=_API_KEY_HDR, scheme_name="ApiKeyAuth", auto_error=False)

# `openapi_extra` de las rutas del flujo de CI, que además del JWT aceptan API key.
API_KEY_ACCESS = {"x-api-key": True, "security": [{"ApiKeyAuth": []}]}


def _accepts_api_key(request: Request) -> bool:
    extra = getattr(request.scope.get("route"), "openapi_extra", None)
    return bool(extra and extra.get("x-api-key"))


async def get_current_user_or_api_key(
    request: Request,
    _scheme: Optional[str] = Depends(_api_key_scheme),
    _jwt: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
    tokens: ITokenDecoder = Depends(get_token_decoder),
    users: IUserReader = Depends(get_authentication_users),
    api_keys: IApiKeyValidator = Depends(get_api_key_validator),
    org_repo: IOrganizationReader = Depends(get_organization_reader),
    membership_repo: IMembershipReader = Depends(get_membership_reader),
) -> CurrentUser:
    raw_key = request.headers.get(_API_KEY_HDR)
    if raw_key:
        api_key_user = await _validate_api_key(raw_key, api_keys, users, org_repo, membership_repo)
        if api_key_user:
            return api_key_user
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=_INVALID_TOKEN)

    credentials = None
    try:
        credentials = await _bearer(request)
    except Exception:
        pass

    if credentials:
        try:
            payload = tokens.decode_token(credentials.credentials)
            db_user = await users.get_by_id(payload.user_id)
            if not db_user or not db_user.is_active:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=_INVALID_TOKEN)
            if (payload.token_version or 0) != db_user.token_version:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=_INVALID_TOKEN)
            return CurrentUser(
                user_id=payload.user_id,
                role=UserRole(payload.role),
                email=payload.email,
                organization_id=payload.organization_id,
            )
        except HTTPException:
            raise
        except ValueError:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=_INVALID_TOKEN)

    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=_INVALID_TOKEN)


async def get_current_user_api_key_only(
    request: Request,
    _scheme: Optional[str] = Depends(_api_key_scheme),
    api_keys: IApiKeyValidator = Depends(get_api_key_validator),
    users: IUserReader = Depends(get_authentication_users),
    org_repo: IOrganizationReader = Depends(get_organization_reader),
    membership_repo: IMembershipReader = Depends(get_membership_reader),
) -> "CurrentUser":
    raw_key = request.headers.get(_API_KEY_HDR)
    if not raw_key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=_INVALID_TOKEN)
    api_key_user = await _validate_api_key(raw_key, api_keys, users, org_repo, membership_repo)
    if not api_key_user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=_INVALID_TOKEN)
    return api_key_user


async def _validate_api_key(
    raw_key: str,
    api_keys: IApiKeyValidator,
    users: IUserReader,
    org_repo: IOrganizationReader,
    membership_repo: IMembershipReader,
) -> Optional[CurrentUser]:
    try:
        api_key = await api_keys.validate_api_key(raw_key)
        if not api_key:
            return None
        db_user = await users.get_by_id(api_key.user_id)
        if not db_user or not db_user.is_active:
            return None
        role = db_user.role
        key_org = api_key.organization_id
        if role != UserRole.U3 and key_org and key_org != db_user.organization_id:
            # La key es de una organización distinta de la activa: manda el rol en esa.
            role = await resolve_org_role(api_key.user_id, key_org, org_repo, membership_repo)
            if role is None:
                return None
        return CurrentUser(
            user_id=api_key.user_id,
            role=role,
            email=db_user.email if db_user else "api_key_user",
            organization_id=api_key.organization_id,
            auth_via_api_key=True,
        )
    except Exception:
        return None


def get_current_user_id(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
    tokens: ITokenDecoder = Depends(get_token_decoder),
) -> UUID:
    try:
        payload = tokens.decode_token(credentials.credentials)
        return payload.user_id
    except ValueError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=_INVALID_TOKEN)


def get_current_user_role(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
    tokens: ITokenDecoder = Depends(get_token_decoder),
):
    try:
        payload = tokens.decode_token(credentials.credentials)
        return UserRole(payload.role)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=_INVALID_TOKEN)


async def resolve_org_role(user_id: UUID, org_id: UUID, org_repo, membership_repo) -> Optional[UserRole]:
    """Rol del usuario en una organización distinta de la activa; None si no pertenece."""
    org = await org_repo.get_by_id(org_id)
    if not org:
        return None
    if org.owner_id == user_id:
        return UserRole.U4
    membership = await membership_repo.get(user_id, org_id)
    return membership.role if membership else None


@dataclass
class CurrentUser:
    user_id: UUID
    role: UserRole
    email: str
    organization_id: Optional[UUID] = None
    auth_via_api_key: bool = False


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
    tokens: ITokenDecoder = Depends(get_token_decoder),
    users: IUserReader = Depends(get_authentication_users),
    api_keys: IApiKeyValidator = Depends(get_api_key_validator),
    org_repo: IOrganizationReader = Depends(get_organization_reader),
    membership_repo: IMembershipReader = Depends(get_membership_reader),
) -> CurrentUser:
    raw_key = request.headers.get(_API_KEY_HDR)
    if credentials is None and raw_key and _accepts_api_key(request):
        api_key_user = await _validate_api_key(raw_key, api_keys, users, org_repo, membership_repo)
        if api_key_user:
            return api_key_user
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=_INVALID_TOKEN)
    try:
        payload = tokens.decode_token(credentials.credentials)
        user = await users.get_by_id(payload.user_id)
        if not user or not user.is_active:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=_INVALID_TOKEN)
        if (payload.token_version or 0) != user.token_version:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=_INVALID_TOKEN)
        return CurrentUser(
            user_id=payload.user_id,
            role=UserRole(payload.role),
            email=payload.email,
            organization_id=payload.organization_id,
        )
    except HTTPException:
        raise
    except ValueError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=_INVALID_TOKEN)
