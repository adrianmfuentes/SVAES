from uuid import UUID

from features.verification.application.ports.i_template_repository import ITemplateRepository


class GetTemplate:
    """Consulta una plantilla."""

    def __init__(self, template_repository: ITemplateRepository) -> None:
        self._template_repo = template_repository

    async def execute(self, template_id: UUID):
        return await self._template_repo.get_by_id(template_id)
