import logging
from uuid import UUID

from features.organizations.application.ports.i_organization_repository import IOrganizationRepository
from features.organizations.domain.organization import Organization
from shared.domain.exceptions import EntityNotFoundError


_log = logging.getLogger(__name__)


class DeleteOrganization:
    """Elimina una organización."""

    def __init__(self, organization_repository: IOrganizationRepository) -> None:
        self._org_repo = organization_repository

    async def execute(self, organization_id: UUID) -> None:
        org = await self._org_repo.get_by_id(organization_id)
        if not org:
            raise EntityNotFoundError(f"Organización no encontrada: {organization_id}")

        await self._org_repo.delete(organization_id)
        _log.info("Organization deleted: id=%s name=%s", organization_id, org.name)
