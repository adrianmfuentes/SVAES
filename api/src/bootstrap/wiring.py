"""Publica en `app.state` las factorías que leen los providers de `shared` y de cada feature.

Cada entrada es una factoría, no una instancia: los providers la invocan en cada
petición, así que repositorios, casos de uso y unidades de trabajo no se comparten.
"""
from fastapi import FastAPI

from bootstrap import repositories
from bootstrap.containers import (
    audit,
    connectors,
    feedback,
    identity,
    notifications,
    organizations,
    projects_releases,
    reporting,
    verification,
)

_FACTORIES = {
    "api_key_repository": repositories.get_api_key_repository,
    "connector_registry": repositories.get_connector_registry,
    "connector_repository": repositories.get_connector_repository,
    "custom_role_repository": repositories.get_custom_role_repository,
    "notification_repository": repositories.get_notification_repository,
    "organization_repository": repositories.get_organization_repository,
    "profile_repository": repositories.get_profile_repository,
    "project_repository": repositories.get_project_repository,
    "release_repository": repositories.get_release_repository,
    "rule_repository": repositories.get_rule_repository,
    "user_membership_repository": repositories.get_user_membership_repository,
    "user_repository": repositories.get_user_repository,
    "verification_result_repository": repositories.get_verification_result_repository,
    "access_request_repository": identity.get_access_request_repository,
    "activate_account": identity.get_activate_account,
    "api_key_validator": identity.get_api_key_validator,
    "artifact_ref_verifier": connectors.get_connector_service,
    "artifact_service": projects_releases.get_artifact_service,
    "auth_service": identity.get_auth_service,
    "connector_service": connectors.get_connector_service,
    "create_access_request": identity.get_create_access_request,
    "create_organization": organizations.build_create_organization,
    "get_organization": organizations.build_get_organization,
    "list_organizations": organizations.build_list_organizations,
    "restore_organization": organizations.build_restore_organization,
    "transfer_ownership": organizations.build_transfer_ownership,
    "custom_role_service": identity.get_custom_role_service,
    "export_service": reporting.get_export_service,
    "jwt_handler": identity.get_jwt_handler,
    "list_audit_logs": audit.get_list_audit_logs,
    "list_public_feedback": feedback.get_list_public_feedback,
    "notification_service": notifications.get_notification_service,
    "notification_user_repository": notifications.get_user_directory,
    "organization_directory": identity.get_organization_directory,
    "password_reset_request": identity.get_password_reset_request,
    "profile_service": verification.get_profile_service,
    "project_service": projects_releases.get_project_service,
    "release_service": projects_releases.get_release_service,
    "reporting_release_repository": reporting.get_release_source,
    "reporting_result_repository": reporting.get_result_source,
    "reset_password": identity.get_reset_password,
    "rules_service": verification.get_rules_service,
    "submit_feedback": feedback.get_submit_feedback,
    "task_service": verification.get_task_service,
    "template_service": verification.get_template_service,
    "user_service": identity.get_user_service,
    "verification_service": verification.get_verification_service,
    "verification_result_lookup": verification.get_verification_service,
    "webhook_use_case": connectors.get_webhook_use_case,
}


def register_providers(app: FastAPI) -> None:
    for name, factory in _FACTORIES.items():
        setattr(app.state, name, factory)
