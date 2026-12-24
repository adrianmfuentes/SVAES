"""Destinatarios, preferencias y canales para avisar de un resultado."""
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Protocol
from uuid import UUID


@dataclass(frozen=True)
class Recipient:
    id: UUID
    email: str
    display_name: str


@dataclass(frozen=True)
class TeamChannel:
    id: UUID
    channel_type: str
    enabled: bool
    config_data: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class EventSubscription:
    enabled: bool


class IRecipientDirectory(Protocol):
    async def get_by_id(self, user_id: UUID) -> Optional[Recipient]: ...


class ITeamNotifications(Protocol):
    async def list_channels(self, organization_id: UUID) -> List[TeamChannel]: ...

    async def get_subscription(self, user_id: UUID, event_type: str) -> Optional[EventSubscription]: ...


ITeamChannelSender = Callable[[TeamChannel, str, Dict[str, Any]], Awaitable[object]]
