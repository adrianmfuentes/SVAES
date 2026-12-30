from uuid import UUID

from features.projects_releases.application.ports.i_project_directories import IOrganizationDirectory
from features.projects_releases.application.ports.i_project_repository import IProjectRepository
from features.projects_releases.domain.project import Project
from shared.domain.exceptions import EntityNotFoundError


class CreateProject:
    """Crea un proyecto en una organización."""

    def __init__(
        self,
        project_repository: IProjectRepository,
        organization_repository: IOrganizationDirectory,
    ) -> None:
        self._project_repo = project_repository
        self._org_repo = organization_repository

    async def execute(
        self,
        organization_id: UUID,
        name: str,
        description: str,
        profile_id: UUID,
    ) -> Project:
        org = await self._org_repo.get_by_id(organization_id)
        if not org:
            raise EntityNotFoundError(f"Organización no encontrada: {organization_id}")

        project = Project(
            organization_id=organization_id,
            name=name,
            description=description,
            profile_id=profile_id,
        )
        return await self._project_repo.create(project)
