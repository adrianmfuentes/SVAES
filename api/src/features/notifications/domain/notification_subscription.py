from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID
import uuid


@dataclass
class NotificationSubscription:
    user_id: UUID
    event_type: str
    enabled: bool = True
    id: UUID = field(default_factory=uuid.uuid4)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


SUPPORTED_EVENT_TYPES = {"RELEASE_VALIDATED", "RELEASE_INVALIDATED", "RELEASE_PENDING", "WEEKLY_DIGEST", "DRIFT_DETECTED"}
PREFERENCE_EVENT_MAP = {
    "release_validated": "RELEASE_VALIDATED",
    "release_invalidated": "RELEASE_INVALIDATED",
    "release_pending_reminder": "RELEASE_PENDING",
    "weekly_digest": "WEEKLY_DIGEST",
}
EVENT_PREFERENCE_MAP = {v: k for k, v in PREFERENCE_EVENT_MAP.items()}
