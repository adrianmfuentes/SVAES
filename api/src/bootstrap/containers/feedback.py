from shared.infrastructure.smtp_mailer import email_service
from features.feedback.application.public_feedback.list_public_feedback import ListPublicFeedback
from features.feedback.application.public_feedback.submit_feedback import SubmitFeedback
from features.feedback.infrastructure.feedback_repository import SqlFeedbackRepository


def build_submit_feedback() -> SubmitFeedback:
    return SubmitFeedback(SqlFeedbackRepository(), email_service)


def build_list_public_feedback() -> ListPublicFeedback:
    return ListPublicFeedback(SqlFeedbackRepository())
