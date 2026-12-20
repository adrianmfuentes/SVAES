"""Preferencias de notificación y eventos de NotifyResult."""
import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from features.verification.application.use_cases.notify_result import NotifyResult
from shared.domain.enums import ReleaseStatus, VerdictType


class TestNotifyResult:
    @pytest.fixture(autouse=True)
    def setup(self) -> None:
        self.users = AsyncMock()
        self.notifications = AsyncMock()
        self.mailer = AsyncMock()
        self.send = AsyncMock()
        self.user = MagicMock(id=uuid.uuid4(), email="test@example.com", display_name="Test User")
        self.users.get_by_id.return_value = self.user
        self.notifications.get_subscription.return_value = None
        self.release = MagicMock(created_by=self.user.id, organization_id=None, previous_status=None)
        self.release.name = "My Release"
        self.notify = NotifyResult(
            users=self.users, notifications=self.notifications, send=self.send,
            mailer=self.mailer, outbound_channels=set(), app_base_url="http://localhost",
        )

    async def run(self, verdict: VerdictType, triggered_by: str = "manual") -> None:
        await self.notify.execute(uuid.uuid4(), self.release, MagicMock(verdict=verdict), triggered_by)

    @pytest.mark.parametrize("enabled", [True, False])
    async def test_respects_the_preference(self, enabled) -> None:
        self.notifications.get_subscription.return_value = MagicMock(enabled=enabled)
        await self.run(VerdictType.VALID)
        assert self.mailer.send_verification_result_email.called is enabled

    async def test_scheduled_drift_to_incomplete_notifies_team_channels(self) -> None:
        self.release.organization_id = uuid.uuid4()
        self.release.previous_status = ReleaseStatus.VALIDA
        self.notifications.list_channels.return_value = [MagicMock(enabled=True, channel_type="SLACK")]
        self.notify._outbound_channels = {"SLACK"}
        await self.run(VerdictType.INCOMPLETE, "scheduled")
        assert self.send.call_args.args[1] == "DRIFT_DETECTED"
