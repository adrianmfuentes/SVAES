"""Puertos de `verification` sobre entregas, conectores, usuarios y notificaciones."""
from uuid import UUID

from features.connectors.application.ports.i_connector_repository import IConnectorRepository
from features.identity.application.ports.i_user_repository import IUserRepository
from features.notifications.application.ports.i_notification_repository import INotificationRepository
from features.projects_releases.application.ports.i_release_repository import IReleaseRepository
from features.projects_releases.domain.release import Release
from features.verification.application.ports.i_connector_gateway import ConnectorRef
from features.verification.application.ports.i_notification_gateway import (
    EventSubscription,
    Recipient,
    TeamChannel,
)
from features.verification.application.ports.i_release_gateway import (
    VerifiableArtifact,
    VerifiableRelease,
)
from shared.domain.enums import ReleaseStatus


def _verifiable(release: Release) -> VerifiableRelease:
    return VerifiableRelease(
        id=release.id,
        name=release.name,
        version=release.version,
        status=release.status,
        profile_id=release.profile_id,
        created_by=release.created_by,
        artifacts=[
            VerifiableArtifact(
                id=a.id,
                artifact_type=a.artifact_type,
                external_ref=a.external_ref,
                connector_implementation=a.connector_implementation,
                connector_instance_id=a.connector_instance_id,
            )
            for a in release.artifacts or []
        ],
        organization_id=release.organization_id,
        project_name=release.project_name,
        pending_task_id=release.pending_task_id,
        previous_status=release.previous_status,
    )


class VerifiableReleases:
    def __init__(self, releases: IReleaseRepository) -> None:
        self._releases = releases

    async def get_by_id(self, release_id: UUID) -> VerifiableRelease | None:
        release = await self._releases.get_by_id(release_id)
        return _verifiable(release) if release else None

    async def list_by_profile(
        self, profile_id: UUID, statuses: list[ReleaseStatus]
    ) -> list[VerifiableRelease]:
        releases = await self._releases.list_by_profile(profile_id, statuses=statuses)
        return [_verifiable(r) for r in releases]

    async def update_status(self, release_id: UUID, status: ReleaseStatus) -> None:
        await self._releases.update_status(release_id, status)

    async def update_pending_task(
        self, release_id: UUID, task_id: str | None, previous_status: ReleaseStatus | None
    ) -> None:
        await self._releases.update_pending_task(release_id, task_id, previous_status)

    async def complete_verification(self, release_id: UUID, task_id: str, status: ReleaseStatus) -> bool:
        return await self._releases.complete_verification(release_id, task_id, status)


class VerificationConnectors:
    def __init__(self, connectors: IConnectorRepository) -> None:
        self._connectors = connectors

    async def get_by_id(self, instance_id: UUID) -> ConnectorRef | None:
        connector = await self._connectors.get_by_id(instance_id)
        if not connector:
            return None
        return ConnectorRef(
            id=connector.id,
            name=connector.name,
            connector_type=connector.connector_type,
            connector_implementation=connector.connector_implementation,
            encrypted_credentials=connector.encrypted_credentials,
        )


class VerificationRecipients:
    def __init__(self, users: IUserRepository) -> None:
        self._users = users

    async def get_by_id(self, user_id: UUID) -> Recipient | None:
        user = await self._users.get_by_id(user_id)
        return Recipient(id=user.id, email=user.email, display_name=user.display_name) if user else None


class TeamNotifications:
    def __init__(self, notifications: INotificationRepository) -> None:
        self._notifications = notifications

    async def list_channels(self, organization_id: UUID) -> list[TeamChannel]:
        return [
            TeamChannel(id=c.id, channel_type=c.channel_type, enabled=c.enabled, config_data=c.config_data)
            for c in await self._notifications.list_channels(organization_id)
        ]

    async def get_subscription(self, user_id: UUID, event_type: str) -> EventSubscription | None:
        subscription = await self._notifications.get_subscription(user_id, event_type)
        return EventSubscription(enabled=subscription.enabled) if subscription else None
