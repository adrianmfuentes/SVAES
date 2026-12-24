from typing import Optional
from uuid import UUID

from features.organizations.application.ports.i_organization_repository import IOrganizationRepository
from features.organizations.application.ports.i_organization_members import IOrganizationMembers
from features.organizations.domain.organization import Organization
from shared.domain.enums import UserRole
from shared.domain.exceptions import DuplicateEntityError, ValidationError


class ProvisionOrganization:
    """Da de alta una organización y, si se indica, incorpora a su propietario.

    No abre transacción: la decide quien lo invoca.
    """

    def __init__(
        self,
        organization_repository: IOrganizationRepository,
        members: Optional[IOrganizationMembers] = None,
    ) -> None:
        self._org_repo = organization_repository
        self._members = members

    async def execute(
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
