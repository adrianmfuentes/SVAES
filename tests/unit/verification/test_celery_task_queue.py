from unittest.mock import MagicMock, patch

import pytest

from shared.infrastructure.queue.celery_task_queue import CeleryTaskQueue
from shared.application.i_task_queue import TaskStatus


class TestCeleryTaskQueue:
    @pytest.mark.asyncio
    async def test_get_task_status_unknown(self):
        mock_result = MagicMock()
        mock_result.status = "NONEXISTENT_STATUS"
        mock_celery_app = MagicMock()
        mock_celery_app.AsyncResult.return_value = mock_result

        queue = CeleryTaskQueue()

        with patch(
            "shared.infrastructure.queue.celery_task_queue.celery_app",
            mock_celery_app,
        ):
            status = await queue.get_task_status("task-unknown")

        assert status == TaskStatus.PENDING
