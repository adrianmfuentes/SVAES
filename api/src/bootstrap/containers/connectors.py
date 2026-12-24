from __future__ import annotations

from bootstrap.adapters.connectors import WebhookOrganizations, WebhookProjects
from bootstrap.containers.projects_releases import get_artifact_service, get_release_service
from bootstrap.containers.verification import get_verification_service
from bootstrap.repositories import get_connector_registry, get_connector_repository, get_organization_repository, get_project_repository
from features.connectors.application.ports.i_connector_service import IConnectorService
from features.connectors.application.use_cases.connector_service import ConnectorService
from features.connectors.application.use_cases.handle_incoming_webhook import HandleIncomingWebhookUseCase
from features.connectors.infrastructure.gateways.artifact_probe import HttpConnectorArtifactProbe
from shared.infrastructure.audit_db import get_audit_logger
from shared.infrastructure.fernet_encryptor import create_credential_encryptor


def get_webhook_use_case() -> HandleIncomingWebhookUseCase:
    return HandleIncomingWebhookUseCase(
        connector_repository=get_connector_repository(),
        project_repository=WebhookProjects(get_project_repository()),
        organization_repository=WebhookOrganizations(get_organization_repository()),
        release_service=get_release_service(),
        artifact_service=get_artifact_service(),
        verification_service=get_verification_service(),
        credential_encryptor=create_credential_encryptor(),
    )


def get_connector_service() -> IConnectorService:
    return ConnectorService(
        connector_repository=get_connector_repository(),
        connector_registry=get_connector_registry(),
        credential_encryptor=create_credential_encryptor(),
        audit_logger=get_audit_logger(),
        artifact_probe=HttpConnectorArtifactProbe(),
    )
