"""Los adaptadores de `bootstrap` traducen entidades de una feature a los DTO de quien las consume."""
from dataclasses import asdict
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from bootstrap.adapters.connectors import WebhookOrganizations, WebhookProjects
from bootstrap.adapters.identity import OrganizationDirectory
from bootstrap.adapters.notifications import NotificationUsers
from bootstrap.adapters.organizations import OrganizationMembers
from bootstrap.adapters.projects_releases import (
    ArtifactConnectors,
    OwningOrganizations,
    ProjectViewers,
    VerificationProfiles,
)
from bootstrap.adapters.reporting import ReportedProjects, ReportedReleases, ReportedResults
from bootstrap.adapters.verification import (
    TeamNotifications,
    VerifiableReleases,
    VerificationConnectors,
    VerificationRecipients,
)
from features.connectors.domain.connector_instance import ConnectorInstance
from features.identity.domain.user import User
from features.notifications.domain.notification_channel import NotificationChannel
from features.notifications.domain.notification_subscription import NotificationSubscription
from features.organizations.domain.organization import Organization
from features.projects_releases.domain.artifact import Artifact
from features.projects_releases.domain.project import Project
from features.projects_releases.domain.release import Release
from features.verification.domain.verification_profile import VerificationProfile
from features.verification.domain.verification_result import VerificationResult
from shared.domain.enums import ConnectorStatus, ReleaseStatus, UserRole, VerdictType


def _user() -> User:
    return User(
        id=uuid4(), email="a@b.es", hashed_password="x", display_name="Ana",
        role=UserRole.U4, organization_ids=[uuid4()],
    )


def _release() -> Release:
    release_id = uuid4()
    return Release(
        id=release_id, name="Entrega", project_id=uuid4(), profile_id=uuid4(), version="1.0.0",
        created_by=uuid4(), status=ReleaseStatus.VALIDA, organization_id=uuid4(),
        project_name="Proyecto", pending_task_id="t-1", previous_status=ReleaseStatus.PENDIENTE,
        artifacts=[Artifact(
            release_id=release_id, connector_instance_id=uuid4(), connector_implementation="GITHUB",
            artifact_type="CODIGO", external_ref="v1",
        )],
    )


def _connector() -> ConnectorInstance:
    return ConnectorInstance(
        id=uuid4(), organization_id=uuid4(), connector_type="REPO_CODIGO",
        connector_implementation="GITHUB", name="gh", encrypted_credentials=b"x",
        status=ConnectorStatus.ACTIVO,
    )


def _repo(**methods) -> AsyncMock:
    return AsyncMock(**{f"{name}.return_value": value for name, value in methods.items()})


def _assert_copies(dto, entity) -> None:
    """Cada campo del DTO lleva el valor del atributo homónimo de la entidad."""
    for name, value in asdict(dto).items():
        if name != "artifacts":
            assert value == getattr(entity, name), name


@pytest.mark.parametrize("adapter, entity", [
    (OrganizationMembers, _user()),
    (NotificationUsers, _user()),
    (ProjectViewers, _user()),
    (VerificationRecipients, _user()),
    (OrganizationDirectory, Organization(name="Acme", slug="acme", owner_id=uuid4())),
    (OwningOrganizations, Organization(name="Acme", slug="acme")),
    (WebhookOrganizations, Organization(name="Acme", slug="acme", owner_id=uuid4())),
    (WebhookProjects, Project(organization_id=uuid4(), name="p", description="d", profile_id=uuid4())),
    (ReportedProjects, Project(organization_id=uuid4(), name="p", description="d", profile_id=uuid4())),
    (VerificationProfiles, VerificationProfile(id=uuid4(), name="perfil", organization_id=uuid4())),
    (ArtifactConnectors, _connector()),
    (VerificationConnectors, _connector()),
    (VerifiableReleases, _release()),
    (ReportedReleases, _release()),
])
async def test_get_by_id_translates_the_entity(adapter, entity):
    found = await adapter(_repo(get_by_id=entity)).get_by_id(uuid4())
    missing = await adapter(_repo(get_by_id=None)).get_by_id(uuid4())

    _assert_copies(found, entity)
    assert missing is None


async def test_verifiable_release_keeps_its_artifacts():
    release = _release()

    found = await VerifiableReleases(_repo(list_by_profile=[release])).list_by_profile(uuid4(), statuses=[])

    _assert_copies(found[0].artifacts[0], release.artifacts[0])


async def test_reported_results_translate_the_entity():
    result = VerificationResult(release_id=uuid4(), verdict=VerdictType.VALID, duration_ms=7)
    results = ReportedResults(_repo(find_by_id=result, find_by_release=[result]))

    _assert_copies(await results.find_by_id(result.id), result)
    _assert_copies((await results.find_by_release(result.release_id))[0], result)


async def test_team_notifications_translate_channels_and_subscriptions():
    channel = NotificationChannel(organization_id=uuid4(), channel_type="SLACK", enabled=True,
                                  config_data={"webhook_url": "https://example.org"})
    subscription = NotificationSubscription(user_id=uuid4(), event_type="RELEASE_VALIDATED", enabled=False)
    notifications = TeamNotifications(_repo(list_channels=[channel], get_subscription=subscription))

    _assert_copies((await notifications.list_channels(uuid4()))[0], channel)
    _assert_copies(await notifications.get_subscription(uuid4(), "RELEASE_VALIDATED"), subscription)


async def test_joining_an_organization_activates_it_and_creates_the_membership():
    user, organization_id = _user(), uuid4()
    users, memberships = _repo(get_by_id=user), AsyncMock()

    await OrganizationMembers(users, memberships).join(user.id, organization_id)

    assert user.organization_id == organization_id
    users.update.assert_awaited_once_with(user)
    membership = memberships.create.await_args.args[0]
    assert (membership.user_id, membership.organization_id, membership.role) == (user.id, organization_id, UserRole.U4)
