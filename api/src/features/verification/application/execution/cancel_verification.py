import logging
from uuid import UUID

from features.verification.application.ports.i_release_gateway import IReleaseGateway
from shared.application.i_task_queue import ITaskQueue
from shared.domain.enums import ReleaseStatus
from shared.domain.exceptions import ValidationError
from features.verification.application.messages import RELEASE_NOT_FOUND


_log = logging.getLogger(__name__)


class CancelVerification:
    """Cancela la verificación en curso y restaura el estado."""

    def __init__(self, release_repository: IReleaseGateway, task_queue: ITaskQueue) -> None:
        self._release_repo = release_repository
        self._task_queue = task_queue

    async def execute(self, release_id: UUID) -> bool:
        release = await self._release_repo.get_by_id(release_id)
        if not release:
            raise ValidationError(RELEASE_NOT_FOUND)

        if release.status != ReleaseStatus.EN_VERIFICACION:
            raise ValidationError(
                f"No se puede cancelar la verificación. La release está en estado {release.status.value}."
            )

        task_id = release.pending_task_id
        if task_id:
            await self._task_queue.cancel_task(task_id)

        previous_status = release.previous_status or ReleaseStatus.PENDIENTE
        await self._release_repo.update_status(release_id, previous_status)
        await self._release_repo.update_pending_task(release_id, None, None)

        _log.info("Verification cancelled: release=%s", release_id)
        return True
