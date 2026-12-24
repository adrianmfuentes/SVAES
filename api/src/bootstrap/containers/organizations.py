from __future__ import annotations

from bootstrap.adapters.organizations import OrganizationMembers
from bootstrap.repositories import get_organization_repository, get_user_membership_repository, get_user_repository
from features.identity.infrastructure.persistence.user_membership_repository import SqlUserMembershipRepository
from features.identity.infrastructure.persistence.user_repository import SqlUserRepository
from features.organizations.application.ports.i_organization_service import IOrganizationService
from features.organizations.application.use_cases.create_organization import CreateOrganization
from features.organizations.application.use_cases.organization_service import OrganizationService
from features.organizations.infrastructure.persistence.organization_repository import SqlOrganizationRepository
from shared.infrastructure.audit_db import get_audit_logger
from shared.infrastructure.database.get_async_session import AsyncSessionLocal
from shared.infrastructure.sql_unit_of_work import SqlUnitOfWork


def get_organization_service() -> IOrganizationService:
    return OrganizationService(
        organization_repository=get_organization_repository(),
        members=OrganizationMembers(get_user_repository(), get_user_membership_repository()),
        audit_logger=get_audit_logger(),
    )


def transactional_organization_service(unit_of_work: SqlUnitOfWork) -> IOrganizationService:
    return OrganizationService(
        organization_repository=SqlOrganizationRepository(unit_of_work.session),
        members=OrganizationMembers(
            SqlUserRepository(unit_of_work.session), SqlUserMembershipRepository(unit_of_work.session),
        ),
        audit_logger=get_audit_logger(),
    )


def get_create_organization() -> CreateOrganization:
    unit_of_work = SqlUnitOfWork(AsyncSessionLocal())
    return CreateOrganization(transactional_organization_service(unit_of_work), unit_of_work)
