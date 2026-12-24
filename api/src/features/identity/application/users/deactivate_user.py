import logging
from uuid import UUID

from features.identity.application.ports.i_user_repository import IUserRepository
from features.identity.domain.user import User
from shared.domain.exceptions import EntityNotFoundError
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent


_log = logging.getLogger(__name__)


class DeactivateUser:
    """Desactiva un usuario."""

    def __init__(self, user_repository: IUserRepository, *, audit_logger: IAuditLogger) -> None:
        self._user_repo = user_repository
        self._audit_logger = audit_logger

    async def execute(self, user_id: UUID, requested_by: UUID) -> User:
        user = await self._user_repo.get_by_id(user_id)
        if not user:
            raise EntityNotFoundError(f"Usuario no encontrado: {user_id}")

        user.is_active = False
        updated = await self._user_repo.update(user)

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.USER_DEACTIVATED,
            user_id=requested_by,
            organization_id=None,
            resource_type="user",
            resource_id=user_id,
            details={"email": user.email},
        ))
        _log.info("User deactivated: by=%s user=%s", requested_by, user_id)
        return updated
