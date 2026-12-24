import logging
from typing import List, Optional, Tuple
from uuid import UUID
from features.organizations.application.ports.i_organization_service import IOrganizationService
from features.organizations.application.ports.i_organization_repository import IOrganizationRepository
from features.organizations.application.ports.i_organization_members import IOrganizationMembers, Member
from features.organizations.domain.organization import Organization
from shared.domain.enums import UserRole
from shared.domain.exceptions import DuplicateEntityError, EntityNotFoundError, ValidationError
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent

_log = logging.getLogger(__name__)


class OrganizationService(IOrganizationService):
    def __init__(
        self,
        organization_repository: IOrganizationRepository,
        members: Optional[IOrganizationMembers] = None,
        *,
        audit_logger: IAuditLogger,
    ) -> None:
        self._org_repo = organization_repository
        self._members = members
        self._audit_logger = audit_logger


    async def create_organization(
        self,
        name: str,
        slug: str,
        owner_id: Optional[UUID] = None,
    ) -> Organization:
        existing = await self._org_repo.get_by_slug(slug)
        if existing:
            raise DuplicateEntityError(f"Ya existe una organización con slug: {slug}")

        owner = None
        if owner_id and self._members:
            owner = await self._members.get_by_id(owner_id)
            if owner and owner.role == UserRole.U3:
                raise ValidationError("El administrador global no puede ser propietario de una organización.")

        org = Organization(name=name, slug=slug, owner_id=owner_id)
        created_org = await self._org_repo.create(org)

        if owner:
            await self._members.join(owner_id, created_org.id)
        return created_org


    async def get_organization(self, organization_id: UUID) -> Optional[Organization]:
        return await self._org_repo.get_by_id(organization_id)


    async def list_organizations(
        self,
        skip: int = 0,
        limit: int = 100,
        active_only: bool = True,
    ) -> List[Organization]:
        return await self._org_repo.list_all(active_only=active_only, skip=skip, limit=limit)


    async def transfer_ownership(
        self,
        organization_id: UUID,
        new_owner_id: UUID,
        requested_by: UUID,
    ) -> Organization:
        org = await self._org_repo.get_by_id(organization_id)
        if not org:
            raise EntityNotFoundError(f"Organización no encontrada: {organization_id}")

        old_owner_id = org.owner_id
        old_owner_user, new_owner_user = await self._resolve_ownership_users(new_owner_id, old_owner_id)

        org.owner_id = new_owner_id
        updated = await self._org_repo.update(org)

        if self._members:
            await self._demote_previous_owner(old_owner_user, old_owner_id, organization_id)
            await self._members.promote_to_manager(new_owner_id, organization_id)

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.ORG_OWNERSHIP_TRANSFERRED,
            user_id=requested_by,
            organization_id=organization_id,
            resource_type="organization",
            resource_id=organization_id,
            details={"old_owner": str(old_owner_id), "new_owner": str(new_owner_id)},
        ))
        _log.info("Org ownership transferred: by=%s org=%s %s->%s", requested_by, organization_id, old_owner_id, new_owner_id)

        return updated

    async def _resolve_ownership_users(
        self,
        new_owner_id: UUID,
        old_owner_id: Optional[UUID],
    ) -> Tuple[Optional[Member], Optional[Member]]:
        if not self._members:
            return None, None

        new_owner_user = await self._members.get_by_id(new_owner_id)
        if not new_owner_user:
            raise EntityNotFoundError(f"Usuario no encontrado: {new_owner_id}")
        if new_owner_user.role == UserRole.U3:
            raise ValidationError("El administrador global no puede ser propietario de una organización.")

        old_owner_user = await self._members.get_by_id(old_owner_id) if old_owner_id else None
        return old_owner_user, new_owner_user

    async def _demote_previous_owner(
        self,
        old_owner_user: Optional[Member],
        old_owner_id: Optional[UUID],
        organization_id: UUID,
    ) -> None:
        if not old_owner_user or old_owner_user.role != UserRole.U4 or not old_owner_id:
            return
        await self._members.demote_to_operator(old_owner_id, organization_id)

    async def restore_organization(self, organization_id: UUID) -> Organization:
        org = await self._org_repo.get_by_id(organization_id)
        if not org:
            raise EntityNotFoundError(f"Organización no encontrada: {organization_id}")

        org.is_active = True
        updated = await self._org_repo.update(org)
        _log.info("Organization restored: id=%s", organization_id)

        return updated

    async def delete_organization(self, organization_id: UUID) -> None:
        org = await self._org_repo.get_by_id(organization_id)
        if not org:
            raise EntityNotFoundError(f"Organización no encontrada: {organization_id}")

        await self._org_repo.delete(organization_id)
        _log.info("Organization deleted: id=%s name=%s", organization_id, org.name)
