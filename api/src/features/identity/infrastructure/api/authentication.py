from typing import Annotated
import hashlib
import logging
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from shared.infrastructure.http.authentication import get_current_user, CurrentUser
from shared.infrastructure.http.providers import get_settings_dependency
from shared.infrastructure.config import Settings
from features.identity.application.account.errors import AccountTokenExpired
from features.identity.application.account.activate_account import ActivateAccount
from features.identity.application.account.request_password_reset import RequestPasswordReset
from features.identity.application.account.reset_password import ResetPassword
from shared.infrastructure.rate_limit import rate_limit_auth
from shared.domain.exceptions import ValidationError, DuplicateEntityError
from shared.domain.enums import UserRole
from shared.infrastructure.api_errors import ERROR_INTERNO, handle_internal_errors
from features.identity.application.authentication.authenticate_user import AuthenticateUser
from features.identity.application.users.create_user import CreateUser
from features.identity.application.account.disable_totp import DisableTotp
from features.identity.application.account.enable_totp import EnableTotp
from features.identity.application.authentication.logout_user import LogoutUser
from features.identity.application.authentication.refresh_access_token import RefreshAccessToken
from features.identity.application.account.setup_totp import SetupTotp
from features.identity.application.authentication.verify_totp_login import VerifyTotpLogin
from features.identity.infrastructure.api.providers import (
    provide_activate_account,
    provide_request_password_reset,
    provide_reset_password,
    provide_authenticate_user,
    provide_create_user,
    provide_disable_totp,
    provide_enable_totp,
    provide_logout_user,
    provide_refresh_access_token,
    provide_setup_totp,
    provide_verify_totp_login,
)
from shared.infrastructure.http.schemas import MessageResponse
from features.identity.infrastructure.api.schemas import (
    LoginResponse,
    RegisteredResponse,
    TokenResponse,
    TotpSetupResponse,
    TwoFactorChallengeResponse,
)

_PASSWORD_UPPER_MSG = "La contraseña debe contener al menos una letra mayúscula" # NOSONAR
_PASSWORD_LOWER_MSG = "La contraseña debe contener al menos una letra minúscula" # NOSONAR
_PASSWORD_DIGIT_MSG = "La contraseña debe contener al menos un número" # NOSONAR

_log = logging.getLogger(__name__)

router = APIRouter(tags=["Auth"])


def _hash_email(email: str) -> str:
    return hashlib.sha256(email.encode()).hexdigest()[:16]


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(..., min_length=1, max_length=255)
    password: str = Field(..., min_length=1, max_length=255)


class RefreshRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    refresh_token: str


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(..., min_length=1, max_length=255)
    password: str = Field(..., min_length=8, max_length=255)
    display_name: str = Field(..., min_length=1, max_length=255)
    accept_terms: bool
    accept_privacy_policy: bool

    @field_validator("password")
    @classmethod
    def password_complexity(cls, v: str) -> str:
        if not any(c.isupper() for c in v):
            raise ValueError(_PASSWORD_UPPER_MSG)
        if not any(c.islower() for c in v):
            raise ValueError(_PASSWORD_LOWER_MSG)
        if not any(c.isdigit() for c in v):
            raise ValueError(_PASSWORD_DIGIT_MSG)
        return v

    @model_validator(mode="after")
    def check_consent(self) -> "RegisterRequest":
        if not self.accept_terms:
            raise ValueError("Debe aceptar los términos de servicio")
        if not self.accept_privacy_policy:
            raise ValueError("Debe aceptar la política de privacidad")
        return self


class TotpVerifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    totp_token: str = Field(..., min_length=1)
    code: str = Field(..., min_length=6, max_length=8)


class TotpCodeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(..., min_length=6, max_length=8)


@router.post("/api/v1/auth/login", response_model=LoginResponse | TwoFactorChallengeResponse)
@rate_limit_auth()
async def login(
    request: Request,
    payload: LoginRequest,
    authenticate_user: Annotated[AuthenticateUser, Depends(provide_authenticate_user)],
):
    try:
        result = await authenticate_user.execute(
            email=payload.email,
            password=payload.password,
        )
        if result.requires_2fa:
            return {"requires_2fa": True, "totp_token": result.totp_token}
        if result.tokens is None:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=ERROR_INTERNO)
        return {
            "access_token": str(result.tokens.access_token),
            "refresh_token": str(result.tokens.refresh_token),
            "token_type": str(result.tokens.token_type),
            "user_id": str(result.user_id),
            "role": str(result.role),
        }
    except HTTPException:
        raise
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=e.message)
    except Exception as e:
        _log.exception("Login failed for user hash=%s", _hash_email(payload.email))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=ERROR_INTERNO)


@router.post("/api/v1/auth/2fa/verify", response_model=LoginResponse)
@rate_limit_auth()
async def verify_2fa(
    request: Request,
    payload: TotpVerifyRequest,
    verify_totp_login: Annotated[VerifyTotpLogin, Depends(provide_verify_totp_login)],
):
    try:
        result = await verify_totp_login.execute(payload.totp_token, payload.code)
        if result.tokens is None:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=ERROR_INTERNO)
        return {
            "access_token": str(result.tokens.access_token),
            "refresh_token": str(result.tokens.refresh_token),
            "token_type": str(result.tokens.token_type),
            "user_id": str(result.user_id),
            "role": str(result.role),
        }
    except HTTPException:
        raise
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=e.message)
    except Exception:
        _log.exception("2FA verify failed")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=ERROR_INTERNO)


@router.get("/api/v1/auth/2fa/setup", response_model=TotpSetupResponse)
async def setup_2fa(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    setup_totp: Annotated[SetupTotp, Depends(provide_setup_totp)],
):
    try:
        result = await setup_totp.execute(current_user.user_id)
        return {
            "totp_uri": result.totp_uri,
            "secret": result.secret,
            "qr_data_url": result.qr_data_url,
        }
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=e.message)
    except Exception:
        _log.exception("2FA setup failed for user=%s", current_user.user_id)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=ERROR_INTERNO)


@router.post("/api/v1/auth/2fa/enable", response_model=MessageResponse)
@rate_limit_auth()
async def enable_2fa(
    request: Request,
    payload: TotpCodeRequest,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    enable_totp: Annotated[EnableTotp, Depends(provide_enable_totp)],
):
    try:
        await enable_totp.execute(current_user.user_id, payload.code)
        return {"message": "2FA activado correctamente"}
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=e.message)
    except Exception:
        _log.exception("2FA enable failed for user=%s", current_user.user_id)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=ERROR_INTERNO)


@router.post("/api/v1/auth/2fa/disable", response_model=MessageResponse)
@rate_limit_auth()
async def disable_2fa(
    request: Request,
    payload: TotpCodeRequest,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    disable_totp: Annotated[DisableTotp, Depends(provide_disable_totp)],
):
    try:
        await disable_totp.execute(current_user.user_id, payload.code)
        return {"message": "2FA desactivado correctamente"}
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=e.message)
    except Exception:
        _log.exception("2FA disable failed for user=%s", current_user.user_id)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=ERROR_INTERNO)


@router.post("/api/v1/auth/register", status_code=status.HTTP_201_CREATED, response_model=RegisteredResponse)
@rate_limit_auth()
async def register(
    request: Request,
    payload: RegisterRequest,
    create_user: Annotated[CreateUser, Depends(provide_create_user)],
    settings: Annotated[Settings, Depends(get_settings_dependency)],
):
    # Sin verificación de email, cualquiera podría registrar el correo de otro y
    # quedarse con la cuenta cuando su dueño fuese invitado.
    if not settings.allow_public_registration:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="El registro público está deshabilitado")
    now = datetime.now(timezone.utc)
    try:
        user = await create_user.execute(
            email=payload.email,
            display_name=payload.display_name,
            password=payload.password,
            role=UserRole.U2,
            terms_accepted_at=now,
            privacy_accepted_at=now,
        )
        return {
            "user_id": str(user.id),
            "links": {
                "terms": "/legal/terms",
                "privacy": "/legal/privacy",
            },
        }
    except DuplicateEntityError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        _log.exception("Register failed for user hash=%s", _hash_email(payload.email))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=ERROR_INTERNO)


@router.post("/api/v1/auth/refresh", response_model=TokenResponse)
@rate_limit_auth()
async def refresh(
    request: Request,
    payload: RefreshRequest,
    refresh_access_token: Annotated[RefreshAccessToken, Depends(provide_refresh_access_token)],
):
    try:
        tokens = await refresh_access_token.execute(payload.refresh_token)
        if not tokens:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token inválido o expirado")
        return {
            "access_token": tokens.access_token,
            "refresh_token": tokens.refresh_token,
            "token_type": tokens.token_type,
        }
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=ERROR_INTERNO)


class ActivateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    activation_token: str = Field(..., min_length=1)
    password: str = Field(..., min_length=8, max_length=255)
    password_confirm: str = Field(..., min_length=1, max_length=255)

    @field_validator("password")
    @classmethod
    def password_complexity(cls, v: str) -> str:
        if not any(c.isupper() for c in v):
            raise ValueError(_PASSWORD_UPPER_MSG)
        if not any(c.islower() for c in v):
            raise ValueError(_PASSWORD_LOWER_MSG)
        if not any(c.isdigit() for c in v):
            raise ValueError(_PASSWORD_DIGIT_MSG)
        if not any(not c.isalnum() for c in v):
            raise ValueError("La contraseña debe contener al menos un carácter especial")
        return v

    @model_validator(mode="after")
    def passwords_match(self) -> "ActivateRequest":
        if self.password != self.password_confirm:
            raise ValueError("Las contraseñas no coinciden")
        return self


@router.post("/api/v1/auth/activate", response_model=TokenResponse)
@rate_limit_auth()
async def activate_account(
    request: Request,
    payload: ActivateRequest,
    use_case: Annotated[ActivateAccount, Depends(provide_activate_account)],
    authenticate_user: Annotated[AuthenticateUser, Depends(provide_authenticate_user)],
):
    try:
        email = await use_case.execute(payload.activation_token, payload.password)
    except AccountTokenExpired as exc:
        raise HTTPException(status_code=status.HTTP_410_GONE, detail=str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    try:
        result = await authenticate_user.execute(email, payload.password)
        if result.tokens is None:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=ERROR_INTERNO)
        return {
            "access_token": str(result.tokens.access_token),
            "refresh_token": str(result.tokens.refresh_token),
            "token_type": str(result.tokens.token_type),
        }
    except HTTPException:
        raise
    except Exception:
        _log.exception("[activate] authenticate failed for hash=%s", _hash_email(email))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=ERROR_INTERNO)


class ForgotPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(..., min_length=1, max_length=255)


class ResetPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(..., min_length=1)
    password: str = Field(..., min_length=8, max_length=255)
    password_confirm: str = Field(..., min_length=1, max_length=255)

    @field_validator("password")
    @classmethod
    def password_complexity(cls, v: str) -> str:
        if not any(c.isupper() for c in v):
            raise ValueError(_PASSWORD_UPPER_MSG)
        if not any(c.islower() for c in v):
            raise ValueError(_PASSWORD_LOWER_MSG)
        if not any(c.isdigit() for c in v):
            raise ValueError(_PASSWORD_DIGIT_MSG)
        if not any(not c.isalnum() for c in v):
            raise ValueError("La contraseña debe contener al menos un carácter especial")
        return v

    @model_validator(mode="after")
    def passwords_match(self) -> "ResetPasswordRequest":
        if self.password != self.password_confirm:
            raise ValueError("Las contraseñas no coinciden")
        return self


@router.post("/api/v1/auth/forgot-password", response_model=MessageResponse)
@rate_limit_auth()
async def forgot_password(
    request: Request,
    payload: ForgotPasswordRequest,
    use_case: Annotated[RequestPasswordReset, Depends(provide_request_password_reset)],
):
    await use_case.execute(payload.email)
    return {"message": "Si el correo est? registrado, recibir?s un enlace para restablecer tu contrase?a."}


@router.post("/api/v1/auth/reset-password", response_model=MessageResponse)
@rate_limit_auth()
async def reset_password(
    request: Request,
    payload: ResetPasswordRequest,
    use_case: Annotated[ResetPassword, Depends(provide_reset_password)],
):
    try:
        await use_case.execute(payload.token, payload.password)
    except AccountTokenExpired as exc:
        raise HTTPException(status_code=status.HTTP_410_GONE, detail=str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return {"message": "Contrase?a actualizada correctamente."}


@router.post("/api/v1/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
@handle_internal_errors
async def logout(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(HTTPBearer())],
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    logout_user: Annotated[LogoutUser, Depends(provide_logout_user)],
):
    await logout_user.execute(current_user.user_id, credentials.credentials)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
