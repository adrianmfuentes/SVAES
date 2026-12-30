import logging
import asyncio
from uuid import uuid4

from features.identity.application.ports.i_user_repository import IUserRepository
from features.identity.application.ports.i_password_hasher import IPasswordHasher
from features.identity.domain.user import User
from shared.domain.enums import UserRole
from shared.domain.exceptions import DuplicateEntityError


_log = logging.getLogger(__name__)


class CreateUser:
    """Registra un usuario activo."""

    def __init__(self, user_repository: IUserRepository, password_hasher: IPasswordHasher) -> None:
        self._user_repo = user_repository
        self._password_hasher = password_hasher

    async def execute(
        self,
        email: str,
        display_name: str,
        password: str,
        role: UserRole,
        terms_accepted_at=None,
        privacy_accepted_at=None,
    ) -> User:
        existing = await self._user_repo.get_by_email(email)
        if existing:
            raise DuplicateEntityError(f"Ya existe un usuario con email: {email}")

        hashed = await asyncio.to_thread(self._password_hasher.hash_password, password)
        user = User(
            id=uuid4(),
            email=email,
            display_name=display_name,
            hashed_password=hashed,
            role=role,
            is_active=True,
            terms_accepted_at=terms_accepted_at,
            privacy_accepted_at=privacy_accepted_at,
        )
        created = await self._user_repo.create(user)
        _log.info("User created: email=%s role=%s", email, role.value)
        return created
