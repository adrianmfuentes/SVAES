"""Casos de uso y puertos que consumen los routers de `notifications`; `bootstrap` rellena `app.state`."""
from fastapi import Request

from features.notifications.application.ports.i_notification_service import INotificationService


def get_notification_service(request: Request) -> INotificationService:
    return request.app.state.notification_service()


def get_user_repository(request: Request):
    return request.app.state.user_repository()
