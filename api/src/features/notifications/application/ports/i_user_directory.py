"""Lo que `notifications` necesita de los usuarios."""
from dataclasses import dataclass
from typing import Optional, Protocol
from uuid import UUID


@dataclass(frozen=True)
class NotificationUser:
    organization_id: Optional[UUID]


class IUserDirectory(Protocol):
    async def get_by_id(self, user_id: UUID) -> Optional[NotificationUser]: ...
