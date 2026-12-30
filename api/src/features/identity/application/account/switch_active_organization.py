import logging
from typing import Optional
from uuid import UUID

from features.identity.application.ports.i_user_repository import IUserRepository
from features.identity.application.ports.i_user_membership_repository import IUserMembershipRepository
from features.identity.domain.user import User
from shared.domain.exceptions import EntityNotFoundError, ValidationError
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent


_log = logging.getLogger(__name__)


class SwitchActiveOrganization:
    """Cambia la organización activa de una cuenta."""

    def __init__(
        self,
        user_repository: IUserRepository,
        user_membership_repository: Optional[IUserMembershipRepository] = None,
        *,
        audit_logger: IAuditLogger,
    ) -> None:
        self._user_repo = user_repository
        self._membership_repo = user_membership_repository
        self._audit_logger = audit_logger

    async def execute(self, user_id: UUID, organization_id: UUID) -> User:
        user = await self._user_repo.get_by_id(user_id)
        if not user:
            raise EntityNotFoundError(f"Usuario no encontrado: {user_id}")

        if not self._membership_repo:
            raise ValidationError("La función multi-organización no está disponible")

        membership = await self._membership_repo.get(user_id, organization_id)
        if not membership:
            raise ValidationError("No perteneces a esta organización")

        user.organization_id = organization_id
        user.role = membership.role
        updated = await self._user_repo.update(user)

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.USER_ORG_SWITCHED,
            user_id=user_id,
            organization_id=organization_id,
            resource_type="user",
            resource_id=user_id,
            details={"new_role": membership.role.value},
        ))
        _log.info("User switched active organization: user=%s org=%s role=%s", user_id, organization_id, membership.role.value)

        return updated
