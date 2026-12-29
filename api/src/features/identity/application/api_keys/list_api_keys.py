from typing import Optional, List
from uuid import UUID

from features.identity.application.ports.i_api_key_repository import IAPIKeyRepository


class ListApiKeys:
    """Lista las claves API de un usuario."""

    def __init__(self, api_key_repository: IAPIKeyRepository) -> None:
        self._repo = api_key_repository

    async def execute(self, user_id: UUID, skip: int = 0, limit: Optional[int] = None) -> List[dict]:
        keys = await self._repo.list_by_user(user_id, skip, limit)
        return [
            {
                "id": str(k.id),
                "name": k.name,
                "prefix": k.prefix,
                "is_active": k.is_active,
                "expires_at": k.expires_at.isoformat() if k.expires_at else None,
                "created_at": k.created_at.isoformat(),
                "last_used_at": k.last_used_at.isoformat() if k.last_used_at else None,
            }
            for k in keys
        ]
