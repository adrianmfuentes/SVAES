import asyncio

from features.identity.application.account.errors import AccountTokenExpired
from features.identity.application.account.expiry import as_utc
from features.identity.application.ports.i_password_hasher import IPasswordHasher
from features.identity.application.ports.i_user_repository import IUserRepository
from shared.application.i_clock import IClock
from shared.domain.exceptions import ValidationError


class ResetPassword:
    """Fija una contraseña nueva con un token de restablecimiento."""

    def __init__(self, users: IUserRepository, passwords: IPasswordHasher, clock: IClock):
        self._users = users
        self._passwords = passwords
        self._clock = clock

    async def execute(self, token: str, password: str) -> None:
        user = await self._users.get_by_password_reset_token(token)
        if not user:
            raise ValidationError("Token de restablecimiento inv?lido.")
        expiry = as_utc(user.password_reset_token_expiry)
        if not expiry or expiry < self._clock.now():
            raise AccountTokenExpired("El token de restablecimiento ha expirado.")

        user.hashed_password = await asyncio.to_thread(self._passwords.hash_password, password)
        user.password_reset_token = None
        user.password_reset_token_expiry = None
        user.token_version += 1
        await self._users.update(user)
