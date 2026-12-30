"""Casos de uso y puertos que consumen los routers de `notifications`; `bootstrap` rellena `app.state`."""
from fastapi import Request

from features.notifications.application.ports.i_user_directory import IUserDirectory
from shared.infrastructure.http.providers import use_case


provide_list_channels = use_case("list_channels")
provide_configure_channel = use_case("configure_channel")
provide_update_channel = use_case("update_channel")
provide_delete_channel = use_case("delete_channel")
provide_send_test_notification = use_case("send_test_notification")
provide_get_notification_preferences = use_case("get_notification_preferences")
provide_update_notification_preferences = use_case("update_notification_preferences")
provide_subscribe_to_event = use_case("subscribe_to_event")
provide_unsubscribe_from_event = use_case("unsubscribe_from_event")


def get_user_repository(request: Request) -> IUserDirectory:
    return request.app.state.notification_user_repository()
