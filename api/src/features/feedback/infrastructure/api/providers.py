"""Casos de uso y puertos que consumen los routers de `feedback`; `bootstrap` rellena `app.state`."""
from fastapi import Request

from features.feedback.application.feedback import SubmitFeedback, ListPublicFeedback


def get_submit_feedback(request: Request) -> SubmitFeedback:
    return request.app.state.submit_feedback()


def get_list_public_feedback(request: Request) -> ListPublicFeedback:
    return request.app.state.list_public_feedback()
