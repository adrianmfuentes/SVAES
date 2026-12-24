from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from typing import Annotated
from shared.infrastructure.http.authentication import get_current_user, CurrentUser
from shared.infrastructure.http.authorization import (
    require_permission,
    require_notification_channel_access,
)
from features.notifications.application.ports.i_user_directory import IUserDirectory
from shared.domain.enums import Permission
from shared.domain.exceptions import EntityNotFoundError, ValidationError
from shared.infrastructure.api_errors import handle_internal_errors
from features.notifications.application.channels.configure_channel import ConfigureChannel
from features.notifications.application.channels.delete_channel import DeleteChannel
from features.notifications.application.preferences.get_notification_preferences import GetNotificationPreferences
from features.notifications.application.channels.list_channels import ListChannels
from features.notifications.application.channels.send_test_notification import SendTestNotification
from features.notifications.application.preferences.subscribe_to_event import SubscribeToEvent
from features.notifications.application.preferences.unsubscribe_from_event import UnsubscribeFromEvent
from features.notifications.application.channels.update_channel import UpdateChannel
from features.notifications.application.preferences.update_notification_preferences import UpdateNotificationPreferences
from features.notifications.infrastructure.api.providers import (
    get_user_repository,
    provide_configure_channel,
    provide_delete_channel,
    provide_get_notification_preferences,
    provide_list_channels,
    provide_send_test_notification,
    provide_subscribe_to_event,
    provide_unsubscribe_from_event,
    provide_update_channel,
    provide_update_notification_preferences,
)
from shared.infrastructure.http.pagination import Pagination
from features.notifications.infrastructure.api.schemas import (
    ChannelCreatedResponse,
    ChannelResponse,
    ChannelStatus,
    ChannelTypesResponse,
    DeliveryResponse,
    PreferencesResponse,
    SubscriptionResponse,
)

router = APIRouter(tags=["Notifications"])


class NotificationChannelConfig(BaseModel):
    model_config = ConfigDict(extra='forbid')
    channel_type: str = Field(..., description="EMAIL, SLACK, MS_TEAMS, GENERIC")
    enabled: bool = True
    config_data: dict = Field(default_factory=dict, description="Channel-specific configuration")


_CHANNEL_CONFIG_SCHEMAS: dict = {
    "EMAIL": {},
    "SLACK": {
        "webhook_url": {
            "type": "string", "label": "notification_field.slack_webhook_url",
            "required": True, "sensitive": True,
        },
    },
    "MS_TEAMS": {
        "webhook_url": {
            "type": "string", "label": "notification_field.teams_webhook_url",
            "required": True, "sensitive": True,
        },
    },
    "GENERIC": {
        "webhook_url": {
            "type": "string", "label": "notification_field.generic_webhook_url",
            "required": True, "sensitive": True,
        },
        "signing_secret": {
            "type": "string", "label": "notification_field.signing_secret",
            "required": False, "sensitive": True,
        },
    },
}


class UserNotificationPreferences(BaseModel):
    model_config = ConfigDict(extra='forbid')
    release_validated: bool = True
    release_invalidated: bool = True
    release_pending_reminder: bool = False
    weekly_digest: bool = True


class SubscriptionRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    event_type: str = Field(..., description="RELEASE_VALIDATED, RELEASE_INVALIDATED, RELEASE_PENDING, WEEKLY_DIGEST")
    enabled: bool = True


@router.get("/api/v1/notifications/channel-types", response_model=ChannelTypesResponse)
async def list_notification_channel_types(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
):
    """Esquema de configuración de cada tipo de canal, para el formulario dinámico del panel admin.

    Retorna:
        - Diccionario `{channel_type: {field: {type,label,required,sensitive}}}`.
    """
    return {"channel_types": list(_CHANNEL_CONFIG_SCHEMAS.keys()), "config_schemas": _CHANNEL_CONFIG_SCHEMAS}


@router.post("/api/v1/notifications/channels/{channel_id}/test", status_code=status.HTTP_200_OK, response_model=DeliveryResponse)
@handle_internal_errors
async def test_notification_channel(
    channel_id: UUID,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.MANAGE_PROFILES))],
    _: Annotated[CurrentUser, Depends(require_notification_channel_access())],
    send_test_notification: Annotated[SendTestNotification, Depends(provide_send_test_notification)],
):
    """Envía un mensaje de prueba al canal saliente (Slack/MS Teams/genérico) configurado.

    Atributos:
        - channel_id: UUID - El ID del canal a probar.

    Retorna:
        - 200 OK con `{"delivered": bool}`.
        - 404 Not Found si el canal no existe.
        - 400 Bad Request si el tipo de canal no soporta envío de prueba (p. ej. EMAIL).
    """
    try:
        delivered = await send_test_notification.execute(channel_id)
        return {"delivered": delivered}
    except EntityNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/api/v1/notifications/channels", response_model=list[ChannelStatus])
@handle_internal_errors
async def list_notification_channels(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    list_channels: Annotated[ListChannels, Depends(provide_list_channels)],
    user_repo: Annotated[IUserDirectory, Depends(get_user_repository)],
    page: Annotated[Pagination, Depends()],
):
    """Lista los canales de notificación disponibles y su configuración.

    Atributos:
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - Lista de canales de notificación configurados para la organización.
        - 500 Internal Server Error para cualquier error inesperado.
    """
    organization_id = current_user.organization_id
    if organization_id is None:
        db_user = await user_repo.get_by_id(current_user.user_id)
        organization_id = db_user.organization_id if db_user else None
    if organization_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Se requiere organizacion")
    try:
        channels = await list_channels.execute(organization_id=organization_id)
        return page.slice(channels)
    except HTTPException:
        raise


@router.post("/api/v1/notifications/channels", status_code=status.HTTP_201_CREATED, response_model=ChannelCreatedResponse)
@handle_internal_errors
async def configure_notification_channel(
    payload: NotificationChannelConfig,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.MANAGE_PROFILES))],
    configure_channel: Annotated[ConfigureChannel, Depends(provide_configure_channel)],
    user_repo: Annotated[IUserDirectory, Depends(get_user_repository)],
):
    """Configura un nuevo canal de notificación para la organización.

    Atributos:
        - payload: Configuración del canal (tipo, habilitado, datos específicos).
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - 201 Created con el ID del canal configurado.
        - 403 Forbidden si el usuario no tiene permisos.
        - 500 Internal Server Error para cualquier error inesperado.
    """
    organization_id = current_user.organization_id
    if organization_id is None:
        db_user = await user_repo.get_by_id(current_user.user_id)
        organization_id = db_user.organization_id if db_user else None
    if organization_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Se requiere organizacion")
    try:
        channel = await configure_channel.execute(
            organization_id=organization_id,
            channel_type=payload.channel_type,
            enabled=payload.enabled,
            config_data=payload.config_data,
        )
        return {"id": str(channel.id), "type": channel.channel_type, "enabled": channel.enabled}
    except HTTPException:
        raise
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))


@router.patch("/api/v1/notifications/channels/{channel_id}", response_model=ChannelResponse)
@handle_internal_errors
async def update_notification_channel(
    channel_id: UUID,
    payload: NotificationChannelConfig,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.MANAGE_PROFILES))],
    _: Annotated[CurrentUser, Depends(require_notification_channel_access())],
    update_channel: Annotated[UpdateChannel, Depends(provide_update_channel)],
):
    """Actualiza la configuración de un canal de notificación.

    Atributos:
        - channel_id: UUID - El ID del canal a actualizar.
        - payload: Nueva configuración del canal.
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - 200 OK con el canal actualizado.
        - 404 Not Found si el canal no existe.
        - 500 Internal Server Error para cualquier error inesperado.
    """
    try:
        channel = await update_channel.execute(
            channel_id=channel_id,
            enabled=payload.enabled,
            config_data=payload.config_data,
        )
        return channel
    except EntityNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.delete("/api/v1/notifications/channels/{channel_id}", status_code=status.HTTP_204_NO_CONTENT)
@handle_internal_errors
async def delete_notification_channel(
    channel_id: UUID,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.MANAGE_PROFILES))],
    _: Annotated[CurrentUser, Depends(require_notification_channel_access())],
    delete_channel: Annotated[DeleteChannel, Depends(provide_delete_channel)],
):
    """Elimina un canal de notificación.

    Atributos:
        - channel_id: UUID - El ID del canal a eliminar.
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - 204 No Content si el canal fue eliminado correctamente.
        - 404 Not Found si el canal no existe.
        - 500 Internal Server Error para cualquier error inesperado.
    """
    try:
        await delete_channel.execute(channel_id=channel_id)
    except EntityNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/api/v1/notifications/preferences", response_model=PreferencesResponse)
@handle_internal_errors
async def get_notification_preferences(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    use_case: Annotated[GetNotificationPreferences, Depends(provide_get_notification_preferences)],
):
    """Obtiene las preferencias de notificación del usuario actual.

    Atributos:
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - Preferencias de notificación del usuario.
        - 500 Internal Server Error para cualquier error inesperado.
    """
    preferences = await use_case.execute(user_id=current_user.user_id)
    return preferences


@router.patch("/api/v1/notifications/preferences", response_model=PreferencesResponse)
@handle_internal_errors
async def update_notification_preferences(
    payload: UserNotificationPreferences,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    use_case: Annotated[UpdateNotificationPreferences, Depends(provide_update_notification_preferences)],
):
    """Actualiza las preferencias de notificación del usuario actual.

    Atributos:
        - payload: Nuevas preferencias de notificación.
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - 200 OK con las preferencias actualizadas.
        - 500 Internal Server Error para cualquier error inesperado.
    """
    preferences = await use_case.execute(
        user_id=current_user.user_id,
        release_validated=payload.release_validated,
        release_invalidated=payload.release_invalidated,
        release_pending_reminder=payload.release_pending_reminder,
        weekly_digest=payload.weekly_digest,
    )
    return preferences


@router.post("/api/v1/notifications/subscriptions", status_code=status.HTTP_201_CREATED, response_model=SubscriptionResponse)
@handle_internal_errors
async def subscribe_to_event(
    payload: SubscriptionRequest,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    use_case: Annotated[SubscribeToEvent, Depends(provide_subscribe_to_event)],
):
    """Suscribe al usuario a un tipo de evento de notificación.

    Atributos:
        - payload: Tipo de evento y habilitación.
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - 201 Created con la suscripción creada.
        - 500 Internal Server Error para cualquier error inesperado.
    """
    try:
        subscription = await use_case.execute(
            user_id=current_user.user_id,
            event_type=payload.event_type,
            enabled=payload.enabled,
        )
        return subscription
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))


@router.delete("/api/v1/notifications/subscriptions/{event_type}", status_code=status.HTTP_204_NO_CONTENT)
@handle_internal_errors
async def unsubscribe_from_event(
    event_type: str,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    use_case: Annotated[UnsubscribeFromEvent, Depends(provide_unsubscribe_from_event)],
):
    """Cancela la suscripción del usuario a un tipo de evento.

    Atributos:
        - event_type: str - El tipo de evento al que desea desuscribirse.
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - 204 No Content si la suscripción fue cancelada.
        - 500 Internal Server Error para cualquier error inesperado.
    """
    await use_case.execute(user_id=current_user.user_id, event_type=event_type)
