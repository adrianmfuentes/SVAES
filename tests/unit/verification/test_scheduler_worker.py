"""
Unit tests for features.verification.infrastructure.workers.scheduler_worker
"""
import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

pytestmark = pytest.mark.unit


class TestIsDue:
    """Tests for _is_due helper."""

    def test_no_schedule_returns_false(self):
        from features.verification.infrastructure.workers.scheduler_worker import _is_due

        profile = MagicMock()
        profile.schedule = None
        now = datetime.now(timezone.utc)
        assert _is_due(profile, now) is False

    def test_invalid_cron_returns_false(self):
        from features.verification.infrastructure.workers.scheduler_worker import _is_due

        profile = MagicMock()
        profile.schedule = "invalid cron"
        profile.schedule_last_run_at = None
        profile.created_at = datetime(2020, 1, 1, tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        assert _is_due(profile, now) is False

class TestTriggerDueProfilesAsync:
    """Tests for _trigger_due_profiles_async."""

    @pytest.mark.asyncio
    async def test_all_profiles_not_due(self):

        profile = MagicMock()
        profile.id = "p1"
        profile.schedule = "0 0 1 1 *"
        profile.schedule_last_run_at = datetime.now(timezone.utc)
        profile.created_at = datetime.now(timezone.utc)

        with patch("features.verification.infrastructure.workers.scheduler_worker.SqlProfileRepository") as mock_repo_cls, \
             patch("features.verification.infrastructure.workers.scheduler_worker._is_due", return_value=False):
            mock_repo = AsyncMock()
            mock_repo.list_scheduled = AsyncMock(return_value=[profile])
            mock_repo_cls.return_value = mock_repo

            from features.verification.infrastructure.workers.scheduler_worker import _trigger_due_profiles_async
            result = await _trigger_due_profiles_async()
            assert result["profiles_checked"] == 1
            assert result["triggered"] == 0

    @pytest.mark.asyncio
    async def test_unexpected_error_counts_as_error(self):
        profile = MagicMock()
        profile.id = "p1"
        profile.schedule = "*/1 * * * *"

        release = MagicMock()
        release.id = "r1"

        with patch("features.verification.infrastructure.workers.scheduler_worker.SqlProfileRepository") as mock_prof_repo_cls, \
             patch("features.verification.infrastructure.workers.scheduler_worker.get_release_repository") as mock_rel_repo_cls, \
             patch("features.verification.infrastructure.workers.scheduler_worker._build_verification_service") as mock_build_vs, \
             patch("features.verification.infrastructure.workers.scheduler_worker._is_due", return_value=True):

            mock_prof_repo = AsyncMock()
            mock_prof_repo.list_scheduled = AsyncMock(return_value=[profile])
            mock_prof_repo.update_schedule_last_run = AsyncMock()
            mock_prof_repo_cls.return_value = mock_prof_repo

            mock_rel_repo = AsyncMock()
            mock_rel_repo.list_by_profile = AsyncMock(return_value=[release])
            mock_rel_repo_cls.return_value = mock_rel_repo

            mock_vs = AsyncMock()
            mock_vs.launch_verification = AsyncMock(side_effect=RuntimeError("boom"))
            mock_build_vs.return_value = mock_vs

            from features.verification.infrastructure.workers.scheduler_worker import _trigger_due_profiles_async
            result = await _trigger_due_profiles_async()
            assert result["triggered"] == 0
            assert result["skipped"] == 0
            assert result["errors"] == 1
