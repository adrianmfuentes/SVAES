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

    @pytest.mark.parametrize("verdict,event", [
        (VerdictType.VALID, "RELEASE_VALIDATED"),
        (VerdictType.VALID_WITH_WARNINGS, "RELEASE_VALIDATED"),
        (VerdictType.INVALID, "RELEASE_INVALIDATED"),
        (VerdictType.INCOMPLETE, "RELEASE_INVALIDATED"),
    ])
    async def test_sends_email_when_there_is_no_preference(self, verdict, event) -> None:
        await self.run(verdict)
        self.notifications.get_subscription.assert_called_once_with(self.user.id, event)
        assert self.mailer.send_verification_result_email.call_args.kwargs["verdict"] == verdict.value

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

    async def test_missing_user_skips_the_email(self) -> None:
        self.users.get_by_id.return_value = None
        await self.run(VerdictType.VALID)
        self.mailer.send_verification_result_email.assert_not_called()

    async def test_mailer_failure_does_not_propagate(self) -> None:
        self.mailer.send_verification_result_email.side_effect = RuntimeError("SMTP down")
        await self.run(VerdictType.VALID)
        self.mailer.send_verification_result_email.assert_called_once()
