import asyncio

from features.identity.application.account.errors import AccountTokenExpired
from features.identity.application.account.expiry import as_utc
from features.identity.application.ports.i_password_hasher import IPasswordHasher
from features.identity.application.ports.i_user_repository import IUserRepository
from shared.application.i_clock import IClock
from shared.domain.exceptions import ValidationError


class ActivateAccount:
    """Activa una cuenta invitada y fija su contraseña."""

    def __init__(self, users: IUserRepository, passwords: IPasswordHasher, clock: IClock):
        self._users = users
        self._passwords = passwords
        self._clock = clock

    async def execute(self, token: str, password: str) -> str:
        user = await self._users.get_by_activation_token(token)
        if not user:
            raise ValidationError("Token de activaci?n inv?lido.")
        expiry = as_utc(user.activation_token_expiry)
        if expiry and expiry < self._clock.now():
            raise AccountTokenExpired("El token de activaci?n ha expirado.")

        user.hashed_password = await asyncio.to_thread(self._passwords.hash_password, password)
        user.is_active = True
        user.activation_token = None
        user.activation_token_expiry = None
        user.token_version += 1
        await self._users.update(user)
        return user.email
