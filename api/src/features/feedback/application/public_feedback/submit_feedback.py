import logging

from features.feedback.application.ports.i_feedback_repository import IFeedbackRepository
from shared.application.i_mailer import IMailer


_log = logging.getLogger(__name__)


class SubmitFeedback:
    """Guarda una valoración y avisa por correo."""

    def __init__(self, repository: IFeedbackRepository, mailer: IMailer) -> None:
        self._repository = repository
        self._mailer = mailer

    async def execute(self, name: str, email: str, rating: int, comments: str) -> None:
        await self._repository.add(name, email, rating, comments)
        try:
            await self._mailer.send_feedback_email({
                "name": name, "email": email, "rating": rating, "comments": comments,
            })
            _log.info("Feedback received and email sent")
        except Exception:
            _log.exception("Feedback was persisted but the notification email failed")
