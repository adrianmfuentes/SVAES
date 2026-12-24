"""Puertos de `organizations` sobre `identity`, y de `identity` sobre `organizations`."""
from uuid import UUID, uuid4

from features.identity.application.ports.i_user_membership_repository import IUserMembershipRepository
from features.identity.application.ports.i_user_repository import IUserRepository
from features.identity.domain.user import UserMembership
from features.organizations.application.lifecycle.provision_organization import ProvisionOrganization
from features.organizations.application.ports.i_organization_members import Member
from features.organizations.domain.organization import Organization
from shared.domain.enums import UserRole


class OrganizationMembers:
    def __init__(self, users: IUserRepository, memberships: IUserMembershipRepository | None = None) -> None:
        self._users = users
        self._memberships = memberships

    async def get_by_id(self, user_id: UUID) -> Member | None:
        user = await self._users.get_by_id(user_id)
        return Member(id=user.id, role=user.role) if user else None

    async def join(self, user_id: UUID, organization_id: UUID) -> None:
        user = await self._users.get_by_id(user_id)
        user.organization_id = organization_id
        await self._users.update(user)
        if self._memberships:
            await self._create_membership(user_id, organization_id, user.role)

    async def demote_to_operator(self, user_id: UUID, organization_id: UUID) -> None:
        await self._change_active_role(user_id, UserRole.U2)
        if self._memberships and await self._memberships.get(user_id, organization_id):
            await self._memberships.update_role(user_id, organization_id, UserRole.U2)

    async def promote_to_manager(self, user_id: UUID, organization_id: UUID) -> None:
        await self._change_active_role(user_id, UserRole.U4)
        if not self._memberships:
            return
        if await self._memberships.get(user_id, organization_id):
            await self._memberships.update_role(user_id, organization_id, UserRole.U4)
        else:
            await self._create_membership(user_id, organization_id, UserRole.U4)

    async def _change_active_role(self, user_id: UUID, role: UserRole) -> None:
        user = await self._users.get_by_id(user_id)
        user.role = role
        await self._users.update(user)

    async def _create_membership(self, user_id: UUID, organization_id: UUID, role: UserRole) -> None:
        await self._memberships.create(UserMembership(
            id=uuid4(), user_id=user_id, organization_id=organization_id, role=role,
        ))


class OrganizationProvisioner:
    """Puerto `IOrganizationProvisioner` de `identity`."""

    def __init__(self, provision: ProvisionOrganization) -> None:
        self._provision = provision

    async def create_organization(self, name: str, slug: str, owner_id: UUID) -> Organization:
        return await self._provision.execute(name, slug, owner_id)
