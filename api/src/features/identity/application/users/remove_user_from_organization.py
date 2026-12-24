import logging
from typing import Optional
from uuid import UUID

from features.identity.application.ports.i_user_repository import IUserRepository
from features.identity.application.ports.i_organization_directory import IOrganizationDirectory
from features.identity.application.ports.i_user_membership_repository import IUserMembershipRepository
from shared.domain.enums import UserRole
from shared.domain.exceptions import EntityNotFoundError, ValidationError
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent


_log = logging.getLogger(__name__)


class RemoveUserFromOrganization:
    """Expulsa a un miembro de una organización."""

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

    async def execute(self, user_id: UUID, organization_id: UUID, requested_by: UUID) -> None:
        user = await self._user_repo.get_by_id(user_id)
        if not user:
            raise EntityNotFoundError(f"Usuario no encontrado en esta organización: {user_id}")

        if self._membership_repo:
            membership = await self._membership_repo.get(user_id, organization_id)
            if not membership:
                raise EntityNotFoundError(f"Usuario no encontrado en esta organización: {user_id}")
        elif user.organization_id != organization_id:
            raise EntityNotFoundError(f"Usuario no encontrado en esta organización: {user_id}")

        org = await self._org_repo.get_by_id(organization_id)
        if not org:
            raise EntityNotFoundError(f"Organización no encontrada: {organization_id}")

        if org.owner_id == user_id:
            raise ValidationError("No se puede eliminar al Owner de la organización")

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.USER_REMOVED,
            user_id=requested_by,
            organization_id=organization_id,
            resource_type="user",
            resource_id=user_id,
            details={"removed_user": str(user_id), "email": user.email},
        ))
        _log.info("User removed from org: by=%s user=%s org=%s", requested_by, user_id, organization_id)

        if self._membership_repo:
            await self._membership_repo.delete(user_id, organization_id)

        if user.organization_id == organization_id:
            remaining = await self._membership_repo.list_by_user(user_id) if self._membership_repo else []
            if remaining:
                fallback = remaining[0]
                user.organization_id = fallback.organization_id
                user.role = fallback.role
            else:
                user.organization_id = None
                user.role = UserRole.U2
            await self._user_repo.update(user)
