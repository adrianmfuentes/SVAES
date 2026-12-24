from typing import Optional
from datetime import datetime, timezone

from features.identity.domain.api_key import APIKey
from features.identity.application.ports.i_api_key_repository import IAPIKeyRepository
from features.identity.application.api_keys.key_hash import hash_api_key


class ValidateApiKey:
    """Comprueba una clave API presentada en una petición."""

    def __init__(self, api_key_repository: IAPIKeyRepository, *, api_key_pepper: str) -> None:
        self._repo = api_key_repository
        self._api_key_pepper = api_key_pepper

    async def execute(self, raw_key: str) -> Optional[APIKey]:
        key_hash = hash_api_key(raw_key, self._api_key_pepper)
        api_key = await self._repo.get_by_hash(key_hash)
        if not api_key:
            return None
        if not api_key.is_active:
            return None
        if api_key.expires_at and api_key.expires_at < datetime.now(timezone.utc):
            return None
        api_key.last_used_at = datetime.now(timezone.utc)
        await self._repo.update(api_key)
        return api_key
