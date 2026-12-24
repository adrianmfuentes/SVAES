from shared.application.i_task_queue import ITaskQueue, TaskStatus


class GetTaskStatus:
    """Estado de una tarea de verificación encolada."""

    def __init__(self, task_queue: ITaskQueue) -> None:
        self._task_queue = task_queue

    async def execute(self, task_id: str) -> TaskStatus:
        return await self._task_queue.get_task_status(task_id)
