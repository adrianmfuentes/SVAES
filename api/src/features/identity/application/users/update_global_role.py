import logging
from uuid import UUID

from features.identity.application.ports.i_user_repository import IUserRepository
from features.identity.domain.user import User
from shared.domain.enums import UserRole
from shared.domain.exceptions import EntityNotFoundError
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent


_log = logging.getLogger(__name__)


class UpdateGlobalRole:
    """Cambia el rol de plataforma de un usuario."""

    def __init__(self, user_repository: IUserRepository, *, audit_logger: IAuditLogger) -> None:
        self._user_repo = user_repository
        self._audit_logger = audit_logger

    async def execute(self, user_id: UUID, new_role: UserRole, requested_by: UUID) -> User:
        user = await self._user_repo.get_by_id(user_id)
        if not user:
            raise EntityNotFoundError(f"Usuario no encontrado: {user_id}")

        old_role = user.role
        user.is_platform_admin = new_role == UserRole.U3
        if new_role != UserRole.U3:
            user.role = new_role
        if old_role != new_role:
            user.token_version += 1  # invalida los tokens emitidos con el rol anterior
        updated = await self._user_repo.update(user)

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.USER_ROLE_CHANGED,
            user_id=requested_by,
            organization_id=None,
            resource_type="user",
            resource_id=user_id,
            details={"target_user": str(user_id), "old_role": old_role.value, "new_role": new_role.value},
        ))
        _log.info("Global role changed: by=%s user=%s %s->%s", requested_by, user_id, old_role.value, new_role.value)
        return updated
