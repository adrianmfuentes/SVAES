import logging
from uuid import UUID

from features.verification.application.ports.i_release_gateway import IReleaseGateway
from shared.application.i_task_queue import ITaskQueue
from shared.domain.enums import ReleaseStatus
from shared.domain.exceptions import ValidationError
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent
from features.verification.application.messages import RELEASE_NOT_FOUND


_log = logging.getLogger(__name__)


class LaunchVerification:
    """Encola la verificación de una entrega."""

    def __init__(
        self,
        release_repository: IReleaseGateway,
        task_queue: ITaskQueue,
        *,
        audit_logger: IAuditLogger,
    ) -> None:
        self._release_repo = release_repository
        self._task_queue = task_queue
        self._audit_logger = audit_logger

    async def execute(self, release_id: UUID, requested_by: UUID, triggered_by: str = "manual") -> str:
        release = await self._release_repo.get_by_id(release_id)
        if not release:
            raise ValidationError(RELEASE_NOT_FOUND)

        valid_statuses = (
            ReleaseStatus.BORRADOR,
            ReleaseStatus.PENDIENTE,
            ReleaseStatus.VALIDA,
            ReleaseStatus.NO_VALIDA,
            ReleaseStatus.CON_ADVERTENCIAS,
            ReleaseStatus.INCOMPLETA,
        )

        if release.status not in valid_statuses:
            raise ValidationError(
                f"No se puede iniciar verificación desde estado {release.status.value}. "
                "La release debe estar en BORRADOR, PENDIENTE o tener un resultado previo."
            )

        if not release.artifacts or len(release.artifacts) == 0:
            raise ValidationError("No se puede verificar una release sin artefactos asociados.")

        if not release.profile_id:
            raise ValidationError("No se puede verificar una release sin perfil de verificación.")

        previous_status = release.status
        await self._release_repo.update_pending_task(release_id, None, previous_status)
        await self._release_repo.update_status(release_id, ReleaseStatus.EN_VERIFICACION)
        task_id = await self._task_queue.enqueue_verification_task(release_id, triggered_by=triggered_by)
        await self._release_repo.update_pending_task(release_id, task_id, None)

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.RELEASE_VERIFIED,
            user_id=requested_by,
            organization_id=None,
            resource_type="release",
            resource_id=release_id,
            details={"task_id": task_id, "triggered_by": triggered_by},
        ))
        _log.info("Verification launched: release=%s task=%s triggered_by=%s", release_id, task_id, triggered_by)

        return task_id
