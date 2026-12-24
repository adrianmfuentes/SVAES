import asyncio
from uuid import UUID

from features.identity.application.ports.i_user_repository import IUserRepository
from features.identity.application.ports.i_password_hasher import IPasswordHasher
from shared.domain.exceptions import EntityNotFoundError


class ChangePassword:
    """Cambia la contraseña e invalida las sesiones."""

    def __init__(self, user_repository: IUserRepository, password_hasher: IPasswordHasher) -> None:
        self._user_repo = user_repository
        self._password_hasher = password_hasher

    async def execute(self, user_id: UUID, current_password: str, new_password: str) -> bool:
        user = await self._user_repo.get_by_id(user_id)
        if not user:
            raise EntityNotFoundError(f"Usuario no encontrado: {user_id}")

        if not await asyncio.to_thread(self._password_hasher.verify_password, current_password, user.hashed_password):
            return False

        user.hashed_password = await asyncio.to_thread(self._password_hasher.hash_password, new_password)
        # Invalida todos los access/refresh tokens emitidos antes del cambio de
        # contraseña (otros dispositivos, un token filtrado, etc.), no solo la
        # sesión actual - ver comprobación de `token_version` en get_current_user.
        user.token_version += 1
        await self._user_repo.update(user)
        return True
