from __future__ import annotations

from bootstrap.adapters.connectors import ArtifactRefVerifier, WebhookArtifacts, WebhookReleases, WebhookVerifications, WebhookOrganizations, WebhookProjects
from bootstrap.containers.projects_releases import build_add_artifact, build_create_release
from bootstrap.containers.verification import build_launch_verification
from bootstrap.repositories import get_connector_registry, get_connector_repository, get_organization_repository, get_project_repository
from features.connectors.application.browsing.browse_connector_items import BrowseConnectorItems
from features.connectors.application.browsing.verify_artifact_ref import VerifyArtifactRef
from features.connectors.application.management.check_connector_connection import CheckConnectorConnection
from features.connectors.application.management.delete_connector import DeleteConnector
from features.connectors.application.management.list_connectors import ListConnectors
from features.connectors.application.management.register_connector import RegisterConnector
from features.connectors.application.management.toggle_connector_status import ToggleConnectorStatus
from features.connectors.application.management.update_connector import UpdateConnector
from features.connectors.application.webhooks.configure_webhook import ConfigureWebhook
from features.connectors.application.webhooks.handle_incoming_webhook import HandleIncomingWebhook
from features.connectors.infrastructure.gateways.artifact_probe import HttpConnectorArtifactProbe
from shared.infrastructure.audit_db import get_audit_logger
from shared.infrastructure.fernet_encryptor import create_credential_encryptor


def build_handle_incoming_webhook() -> HandleIncomingWebhook:
    return HandleIncomingWebhook(
        connector_repository=get_connector_repository(),
        project_repository=WebhookProjects(get_project_repository()),
        organization_repository=WebhookOrganizations(get_organization_repository()),
        release_service=WebhookReleases(build_create_release()),
        artifact_service=WebhookArtifacts(build_add_artifact()),
        verification_service=WebhookVerifications(build_launch_verification()),
        credential_encryptor=create_credential_encryptor(),
    )


def build_register_connector() -> RegisterConnector:
    return RegisterConnector(
        get_connector_repository(),
        get_connector_registry(),
        credential_encryptor=create_credential_encryptor(),
        audit_logger=get_audit_logger(),
    )


def build_update_connector() -> UpdateConnector:
    return UpdateConnector(
        get_connector_repository(),
        credential_encryptor=create_credential_encryptor(),
        audit_logger=get_audit_logger(),
    )


def build_check_connector_connection() -> CheckConnectorConnection:
    return CheckConnectorConnection(
        get_connector_repository(),
        get_connector_registry(),
        credential_encryptor=create_credential_encryptor(),
        audit_logger=get_audit_logger(),
    )


def build_list_connectors() -> ListConnectors:
    return ListConnectors(get_connector_repository())


def build_delete_connector() -> DeleteConnector:
    return DeleteConnector(get_connector_repository(), audit_logger=get_audit_logger())


def build_toggle_connector_status() -> ToggleConnectorStatus:
    return ToggleConnectorStatus(get_connector_repository())


def build_browse_connector_items() -> BrowseConnectorItems:
    return BrowseConnectorItems(
        get_connector_repository(),
        get_connector_registry(),
        credential_encryptor=create_credential_encryptor(),
    )


def build_verify_artifact_ref() -> VerifyArtifactRef:
    return VerifyArtifactRef(
        get_connector_repository(),
        get_connector_registry(),
        credential_encryptor=create_credential_encryptor(),
        artifact_probe=HttpConnectorArtifactProbe(),
    )


def build_configure_webhook() -> ConfigureWebhook:
    return ConfigureWebhook(
        get_connector_repository(),
        credential_encryptor=create_credential_encryptor(),
        audit_logger=get_audit_logger(),
    )


def get_artifact_ref_verifier() -> ArtifactRefVerifier:
    return ArtifactRefVerifier(build_verify_artifact_ref())
