from __future__ import annotations

from bootstrap.adapters.organizations import OrganizationMembers
from bootstrap.repositories import get_organization_repository, get_user_membership_repository, get_user_repository
from features.identity.infrastructure.persistence.user_membership_repository import SqlUserMembershipRepository
from features.identity.infrastructure.persistence.user_repository import SqlUserRepository
from features.organizations.application.directory.get_organization import GetOrganization
from features.organizations.application.directory.list_organizations import ListOrganizations
from features.organizations.application.lifecycle.create_organization import CreateOrganization
from features.organizations.application.lifecycle.provision_organization import ProvisionOrganization
from features.organizations.application.lifecycle.restore_organization import RestoreOrganization
from features.organizations.application.ownership.transfer_ownership import TransferOwnership
from features.organizations.infrastructure.persistence.organization_repository import SqlOrganizationRepository
from shared.infrastructure.audit_db import get_audit_logger
from shared.infrastructure.database.get_async_session import AsyncSessionLocal
from shared.infrastructure.sql_unit_of_work import SqlUnitOfWork


def build_get_organization() -> GetOrganization:
    return GetOrganization(get_organization_repository())


def build_list_organizations() -> ListOrganizations:
    return ListOrganizations(get_organization_repository())


def build_restore_organization() -> RestoreOrganization:
    return RestoreOrganization(get_organization_repository())


def build_transfer_ownership() -> TransferOwnership:
    return TransferOwnership(
        get_organization_repository(),
        OrganizationMembers(get_user_repository(), get_user_membership_repository()),
        audit_logger=get_audit_logger(),
    )


def transactional_provision_organization(unit_of_work: SqlUnitOfWork) -> ProvisionOrganization:
    return ProvisionOrganization(
        SqlOrganizationRepository(unit_of_work.session),
        OrganizationMembers(
            SqlUserRepository(unit_of_work.session), SqlUserMembershipRepository(unit_of_work.session),
        ),
    )


def build_create_organization() -> CreateOrganization:
    unit_of_work = SqlUnitOfWork(AsyncSessionLocal())
    return CreateOrganization(transactional_provision_organization(unit_of_work), unit_of_work)
