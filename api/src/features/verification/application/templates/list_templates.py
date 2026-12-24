from uuid import UUID

from features.verification.application.ports.i_template_repository import ITemplateRepository


class ListTemplates:
    """Lista las plantillas de una organización."""

    def __init__(self, template_repository: ITemplateRepository) -> None:
        self._template_repo = template_repository

    async def execute(
        self,
        organization_id: UUID,
        skip: int = 0,
        limit: int = 50,
        include_archived: bool = False,
    ):
        return await self._template_repo.list_by_organization(
            organization_id=organization_id,
            skip=skip,
            limit=limit,
            include_archived=include_archived,
        )
