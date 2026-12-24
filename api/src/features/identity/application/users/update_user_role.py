import logging
from dataclasses import replace
from typing import Optional
from uuid import UUID

from features.identity.application.ports.i_user_repository import IUserRepository
from features.identity.application.ports.i_organization_directory import IOrganizationDirectory
from features.identity.application.ports.i_user_membership_repository import IUserMembershipRepository
from features.identity.domain.user import User
from shared.domain.enums import UserRole
from shared.domain.exceptions import EntityNotFoundError, ValidationError
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent
from features.identity.application.users.organization_role import ensure_organization_role


_log = logging.getLogger(__name__)


class UpdateUserRole:
    """Cambia el rol de un miembro en una organización."""

    def __init__(
        self,
        user_repository: IUserRepository,
        organization_repository: IOrganizationDirectory,
        user_membership_repository: Optional[IUserMembershipRepository] = None,
        *,
        audit_logger: IAuditLogger,
    ) -> None:
        self._user_repo = user_repository
        self._org_repo = organization_repository
        self._membership_repo = user_membership_repository
        self._audit_logger = audit_logger

    async def execute(self, user_id: UUID, organization_id: UUID, new_role: UserRole, requested_by: UUID) -> User:
        user = await self._user_repo.get_by_id(user_id)
        if not user:
            raise EntityNotFoundError(f"Usuario no encontrado en esta organización: {user_id}")

        if self._membership_repo:
            membership = await self._membership_repo.get(user_id, organization_id)
            if not membership:
                raise EntityNotFoundError(f"Usuario no encontrado en esta organización: {user_id}")
            old_role = membership.role
        else:
            if user.organization_id != organization_id:
                raise EntityNotFoundError(f"Usuario no encontrado en esta organización: {user_id}")
            old_role = user.role

        org = await self._org_repo.get_by_id(organization_id)
        if not org:
            raise EntityNotFoundError(f"Organización no encontrada: {organization_id}")

        if org.owner_id == user_id:
            raise ValidationError("No se puede cambiar el rol del Owner de la organización")

        ensure_organization_role(new_role)

        if self._membership_repo:
            await self._membership_repo.update_role(user_id, organization_id, new_role)
            if user.organization_id == organization_id:
                user.role = new_role
                updated = await self._user_repo.update(user)
            else:
                # organization_id is not the user's active org: the change only
                # affects their membership row there, not the in-memory/DB user,
                # whose .role reflects their active org. Return a detached copy
                # so the response shows the role just granted without mutating
                # the shared `user` object (its active role must stay intact).
                updated = replace(user, role=new_role)
        else:
            user.role = new_role
            updated = await self._user_repo.update(user)

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.USER_ROLE_CHANGED,
            user_id=requested_by,
            organization_id=organization_id,
            resource_type="user",
            resource_id=user_id,
            details={"target_user": str(user_id), "old_role": old_role.value, "new_role": new_role.value},
        ))
        _log.info("User role changed: by=%s user=%s org=%s %s->%s", requested_by, user_id, organization_id, old_role.value, new_role.value)

        return updated
