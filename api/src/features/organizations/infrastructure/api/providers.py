"""Casos de uso y puertos que consumen los routers de `organizations`; `bootstrap` rellena `app.state`."""
from fastapi import Request

from features.organizations.application.ports.i_organization_service import IOrganizationService
from features.organizations.application.use_cases.create_organization import CreateOrganization


def get_organization_service(request: Request) -> IOrganizationService:
    return request.app.state.organization_service()


def get_create_organization(request: Request) -> CreateOrganization:
    return request.app.state.create_organization()
