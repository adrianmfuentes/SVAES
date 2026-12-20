"""
Unit tests for outbound notification adapters.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

pytestmark = pytest.mark.unit


class TestSendOutboundNotification:
    """Tests for send_outbound_notification."""

    def _mock_channel(self, channel_type="SLACK", webhook_url="https://hooks.example.com/webhook", signing_secret=None):
        channel = MagicMock()
        channel.channel_type = channel_type
        channel.config_data = {"webhook_url": webhook_url}
        if signing_secret:
            channel.config_data["signing_secret"] = signing_secret
        return channel

    def _make_ctx(self, **overrides):
        ctx = {
            "release_name": "test-release",
            "version": "1.0.0",
            "verdict": "VALID",
        }
        ctx.update(overrides)
        return ctx

    @pytest.mark.asyncio
    async def test_sends_teams_notification(self):
        from features.notifications.infrastructure.gateways.outbound_webhook_sender import send_outbound_notification

        channel = self._mock_channel("MS_TEAMS", "https://hooks.example.com/teams")
        ctx = self._make_ctx()

        with patch("features.notifications.infrastructure.gateways.outbound_webhook_sender.httpx.AsyncClient") as mock_client:
            mock_client.return_value.__aenter__.return_value.post = AsyncMock(
                return_value=MagicMock(raise_for_status=MagicMock())
            )
            result = await send_outbound_notification(channel, "RELEASE_VALIDATED", ctx)
            assert result is True

    @pytest.mark.asyncio
    async def test_adds_signature_header_for_generic_with_secret(self):
        from features.notifications.infrastructure.gateways.outbound_webhook_sender import send_outbound_notification

        channel = self._mock_channel("GENERIC", "https://hooks.example.com/generic", signing_secret="my-secret")
        ctx = self._make_ctx()

        with patch("features.notifications.infrastructure.gateways.outbound_webhook_sender.httpx.AsyncClient") as mock_client:
            mock_post = AsyncMock(return_value=MagicMock(raise_for_status=MagicMock()))
            mock_client.return_value.__aenter__.return_value.post = mock_post
            result = await send_outbound_notification(channel, "RELEASE_VALIDATED", ctx)
            assert result is True
            call_kwargs = mock_post.call_args.kwargs
            assert "X-SVAES-Signature" in call_kwargs["headers"]

    @pytest.mark.asyncio
    async def test_returns_false_on_blocked_url(self):
        from features.notifications.infrastructure.gateways.outbound_webhook_sender import send_outbound_notification

        channel = self._mock_channel("SLACK", "file:///etc/passwd")
        ctx = self._make_ctx()

        result = await send_outbound_notification(channel, "RELEASE_VALIDATED", ctx)
        assert result is False

    @pytest.mark.asyncio
    async def test_returns_false_on_http_error(self):
        from features.notifications.infrastructure.gateways.outbound_webhook_sender import send_outbound_notification

        channel = self._mock_channel("SLACK", "https://hooks.example.com/slack")
        ctx = self._make_ctx()

        with patch("features.notifications.infrastructure.gateways.outbound_webhook_sender.httpx.AsyncClient") as mock_client:
            mock_client.return_value.__aenter__.return_value.post = AsyncMock(
                return_value=MagicMock(raise_for_status=MagicMock(side_effect=Exception("HTTP 500")))
            )
            result = await send_outbound_notification(channel, "RELEASE_VALIDATED", ctx)
            assert result is False
