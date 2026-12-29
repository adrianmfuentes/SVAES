from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class PublicFeedback:
    name: str
    rating: int
    comments: str
    created_at: datetime


class IFeedbackRepository(Protocol):
    async def add(self, name: str, email: str, rating: int, comments: str) -> None: ...
    async def list_recent(self, limit: int, skip: int = 0) -> list[PublicFeedback]: ...
