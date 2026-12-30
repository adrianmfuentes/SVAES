from typing import Optional

from features.identity.application.ports.i_user_repository import IUserRepository
from features.identity.application.ports.i_token_issuer import ITokenIssuer
from features.identity.application.authentication.results import AuthTokens


class RefreshAccessToken:
    """Emite tokens nuevos a partir de un refresh token vigente."""

    def __init__(self, user_repository: IUserRepository, token_service: ITokenIssuer) -> None:
        self._user_repo = user_repository
        self._token_service = token_service

    async def execute(self, refresh_token: str) -> Optional[AuthTokens]:
        if not self._token_service.is_refresh_token(refresh_token):
            return None
        try:
            payload = self._token_service.decode_refresh_token(refresh_token)
        except ValueError:
            return None

        user = await self._user_repo.get_by_id(payload.user_id)
        if not user or not user.is_active:
            return None

        # `token_version` se incrementa en logout/cambio de contraseña: un
        # refresh token emitido antes de eso lleva un `tv` desfasado y no debe
        # poder seguir generando accesos nuevos aunque no haya expirado.
        if (payload.token_version or 0) != user.token_version:
            return None

        access_token = self._token_service.create_access_token(
            user_id=user.id,
            role=user.role.value,
            email=user.email,
            organization_id=user.organization_id,
            expires_in=3600,
            token_version=user.token_version,
        )
        new_refresh_token = self._token_service.create_refresh_token(
            user_id=user.id,
            role=user.role.value,
            email=user.email,
            organization_id=user.organization_id,
            token_version=user.token_version,
        )

        return AuthTokens(access_token=access_token, refresh_token=new_refresh_token)
