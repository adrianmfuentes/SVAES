from features.feedback.application.ports.i_feedback_repository import IFeedbackRepository, PublicFeedback


class ListPublicFeedback:
    """Últimas valoraciones publicables."""

    def __init__(self, repository: IFeedbackRepository) -> None:
        self._repository = repository

    async def execute(self) -> list[PublicFeedback]:
        return await self._repository.list_recent(50)
