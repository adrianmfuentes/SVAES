from __future__ import annotations

from bootstrap.adapters.notifications import NotificationUsers
from bootstrap.repositories import get_notification_repository, get_user_repository
from features.notifications.application.ports.i_user_directory import IUserDirectory
from features.notifications.application.channels.configure_channel import ConfigureChannel
from features.notifications.application.channels.delete_channel import DeleteChannel
from features.notifications.application.channels.list_channels import ListChannels
from features.notifications.application.channels.send_test_notification import SendTestNotification
from features.notifications.application.channels.update_channel import UpdateChannel
from features.notifications.application.preferences.get_notification_preferences import GetNotificationPreferences
from features.notifications.application.preferences.subscribe_to_event import SubscribeToEvent
from features.notifications.application.preferences.unsubscribe_from_event import UnsubscribeFromEvent
from features.notifications.application.preferences.update_notification_preferences import UpdateNotificationPreferences
from features.notifications.infrastructure.gateways.outbound_webhook_sender import send_outbound_notification
from shared.infrastructure.audit_db import get_audit_logger


def build_list_channels() -> ListChannels:
    return ListChannels(get_notification_repository())


def build_configure_channel() -> ConfigureChannel:
    return ConfigureChannel(get_notification_repository(), audit_logger=get_audit_logger())


def build_update_channel() -> UpdateChannel:
    return UpdateChannel(get_notification_repository(), audit_logger=get_audit_logger())


def build_delete_channel() -> DeleteChannel:
    return DeleteChannel(get_notification_repository(), audit_logger=get_audit_logger())


def build_send_test_notification() -> SendTestNotification:
    return SendTestNotification(get_notification_repository(), send_notification=send_outbound_notification)


def build_get_notification_preferences() -> GetNotificationPreferences:
    return GetNotificationPreferences(get_notification_repository())


def build_update_notification_preferences() -> UpdateNotificationPreferences:
    return UpdateNotificationPreferences(get_notification_repository())


def build_subscribe_to_event() -> SubscribeToEvent:
    return SubscribeToEvent(get_notification_repository(), audit_logger=get_audit_logger())


def build_unsubscribe_from_event() -> UnsubscribeFromEvent:
    return UnsubscribeFromEvent(get_notification_repository(), audit_logger=get_audit_logger())


def get_user_directory() -> IUserDirectory:
    return NotificationUsers(get_user_repository())
