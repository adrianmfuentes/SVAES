"""Agrupa los casos de uso de una capacidad bajo un mismo objeto para los tests.

Cada atributo es el `execute` del caso de uso real, así que las aserciones ejercitan
el código de `features/*/application/<capacidad>/<intención>.py`.
"""
import importlib
import inspect
from types import SimpleNamespace

# grupo -> (feature, {operación: "capacidad.modulo:Clase"})
_CATALOG: dict[str, tuple[str, dict[str, str]]] = {
    "organization": ("organizations", {
        "create_organization": "lifecycle.provision_organization:ProvisionOrganization",
        "get_organization": "directory.get_organization:GetOrganization",
        "list_organizations": "directory.list_organizations:ListOrganizations",
        "restore_organization": "lifecycle.restore_organization:RestoreOrganization",
        "delete_organization": "lifecycle.delete_organization:DeleteOrganization",
        "transfer_ownership": "ownership.transfer_ownership:TransferOwnership",
    }),
    "auth": ("identity", {
        "authenticate": "authentication.authenticate_user:AuthenticateUser",
        "verify_totp": "authentication.verify_totp_login:VerifyTotpLogin",
        "setup_totp": "account.setup_totp:SetupTotp",
        "enable_totp": "account.enable_totp:EnableTotp",
        "disable_totp": "account.disable_totp:DisableTotp",
        "refresh_access_token": "authentication.refresh_access_token:RefreshAccessToken",
        "logout": "authentication.logout_user:LogoutUser",
    }),
    "user": ("identity", {
        "get_user_by_id": "account.get_account:GetAccount",
        "update_profile": "account.update_display_name:UpdateDisplayName",
        "change_password": "account.change_password:ChangePassword",
        "delete_user_account": "account.delete_user_account:DeleteUserAccount",
        "list_user_organizations": "account.list_user_organizations:ListUserOrganizations",
        "switch_active_organization": "account.switch_active_organization:SwitchActiveOrganization",
        "list_organization_users": "users.list_organization_users:ListOrganizationUsers",
        "invite_user": "users.invite_user:InviteUser",
        "update_user_role": "users.update_user_role:UpdateUserRole",
        "remove_user_from_organization": "users.remove_user_from_organization:RemoveUserFromOrganization",
        "create_user": "users.create_user:CreateUser",
        "activate_user": "users.activate_user:ActivateUser",
        "deactivate_user": "users.deactivate_user:DeactivateUser",
        "update_global_role": "users.update_global_role:UpdateGlobalRole",
        "list_all_users": "users.list_all_users:ListAllUsers",
    }),
    "custom_role": ("identity", {
        "create_role": "roles.create_role:CreateRole",
        "list_roles": "roles.list_roles:ListRoles",
        "update_role": "roles.update_role:UpdateRole",
        "delete_role": "roles.delete_role:DeleteRole",
    }),
    "api_key": ("identity", {
        "create_api_key": "api_keys.create_api_key:CreateApiKey",
        "list_api_keys": "api_keys.list_api_keys:ListApiKeys",
        "revoke_api_key": "api_keys.revoke_api_key:RevokeApiKey",
        "validate_api_key": "api_keys.validate_api_key:ValidateApiKey",
    }),
    "notification": ("notifications", {
        "list_channels": "channels.list_channels:ListChannels",
        "configure_channel": "channels.configure_channel:ConfigureChannel",
        "update_channel": "channels.update_channel:UpdateChannel",
        "delete_channel": "channels.delete_channel:DeleteChannel",
        "send_test_notification": "channels.send_test_notification:SendTestNotification",
        "get_user_preferences": "preferences.get_notification_preferences:GetNotificationPreferences",
        "update_user_preferences": "preferences.update_notification_preferences:UpdateNotificationPreferences",
        "subscribe": "preferences.subscribe_to_event:SubscribeToEvent",
        "unsubscribe": "preferences.unsubscribe_from_event:UnsubscribeFromEvent",
    }),
    "export": ("reporting", {
        "export_verification_to_pdf": "exports.export_verification_to_pdf:ExportVerificationToPdf",
        "export_project_results_to_csv": "exports.export_project_results_to_csv:ExportProjectResultsToCsv",
    }),
    "connector": ("connectors", {
        "register_connector": "management.register_connector:RegisterConnector",
        "update_connector": "management.update_connector:UpdateConnector",
        "test_connector_connection": "management.check_connector_connection:CheckConnectorConnection",
        "list_connectors": "management.list_connectors:ListConnectors",
        "delete_connector": "management.delete_connector:DeleteConnector",
        "toggle_connector_status": "management.toggle_connector_status:ToggleConnectorStatus",
        "browse_connector_items": "browsing.browse_connector_items:BrowseConnectorItems",
        "verify_artifact_ref": "browsing.verify_artifact_ref:VerifyArtifactRef",
        "configure_webhook": "webhooks.configure_webhook:ConfigureWebhook",
    }),
    "project": ("projects_releases", {
        "create_project": "projects.create_project:CreateProject",
        "list_accessible_projects": "projects.list_accessible_projects:ListAccessibleProjects",
        "list_projects": "projects.list_projects:ListProjects",
        "get_project": "projects.get_project:GetProject",
        "update_project": "projects.update_project:UpdateProject",
        "archive_project": "projects.archive_project:ArchiveProject",
        "unarchive_project": "projects.unarchive_project:UnarchiveProject",
    }),
    "release": ("projects_releases", {
        "create_release": "releases.create_release:CreateRelease",
        "get_release": "releases.get_release:GetRelease",
        "list_releases": "releases.list_releases:ListReleases",
        "update_release": "releases.update_release:UpdateRelease",
        "update_status": "releases.change_release_status:ChangeReleaseStatus",
        "delete_release": "releases.delete_release:DeleteRelease",
        "list_org_releases": "releases.list_organization_releases:ListOrganizationReleases",
        "restore_release": "releases.restore_release:RestoreRelease",
    }),
    "artifact": ("projects_releases", {
        "list_artifacts": "artifacts.list_artifacts:ListArtifacts",
        "add_artifact": "artifacts.add_artifact:AddArtifact",
        "remove_artifact": "artifacts.remove_artifact:RemoveArtifact",
    }),
}


def _load(feature: str, target: str) -> type:
    module, cls = target.split(":")
    return getattr(importlib.import_module(f"features.{feature}.application.{module}"), cls)


def _facade(group: str, parameters: tuple[str, ...]):
    """Factoría con los mismos argumentos que necesitan los casos de uso del grupo."""
    def build(*args, **kwargs):
        dependencies = dict(zip(parameters, args), **kwargs)
        facade = SimpleNamespace(**{f"_{name}": value for name, value in dependencies.items()})
        feature, operations = _CATALOG[group]
        for operation, target in operations.items():
            use_case = _load(feature, target)
            accepted = inspect.signature(use_case).parameters
            instance = use_case(**{k: v for k, v in dependencies.items() if k in accepted})
            setattr(facade, operation, instance.execute)
        return facade

    return build


def assert_factories(group: str, container: str, *, unwired: tuple[str, ...] = ()) -> None:
    """Cada caso de uso del grupo tiene su factoría `build_<intención>` en `bootstrap`."""
    feature, operations = _CATALOG[group]
    factories = importlib.import_module(f"bootstrap.containers.{container}")
    for target in operations.values():
        intent = target.split(":")[0].split(".")[1]
        if intent not in unwired:
            assert isinstance(getattr(factories, f"build_{intent}")(), _load(feature, target))


def override_use_cases(app, group: str, factory) -> None:
    """Sustituye los providers del grupo: cada caso de uso delega en `factory().<operación>`."""
    feature, operations = _CATALOG[group]
    providers = importlib.import_module(f"features.{feature}.infrastructure.api.providers")
    for operation, target in operations.items():
        intent = target.split(":")[0].split(".")[1]
        provider = getattr(providers, f"provide_{intent}", None)
        if provider is not None:
            app.dependency_overrides[provider] = (
                lambda name=operation: SimpleNamespace(execute=getattr(factory(), name))
            )


organization_use_cases = _facade(
    "organization", ("organization_repository", "members"),
)
auth_use_cases = _facade(
    "auth", ("user_repository", "token_service", "password_hasher"),
)
user_use_cases = _facade(
    "user", ("user_repository", "organization_repository", "password_hasher", "user_membership_repository"),
)
custom_role_use_cases = _facade("custom_role", ("custom_role_repository",))
api_key_use_cases = _facade("api_key", ("api_key_repository",))
notification_use_cases = _facade("notification", ("notification_repository",))
export_use_cases = _facade(
    "export",
    ("release_repository", "verification_repository", "project_repository", "pdf_renderer", "csv_exporter"),
)
connector_use_cases = _facade("connector", ("connector_repository", "connector_registry"))
project_use_cases = _facade(
    "project", ("project_repository", "organization_repository", "user_repository", "profile_repository"),
)
release_use_cases = _facade("release", ("release_repository", "project_repository", "profile_repository"))
artifact_use_cases = _facade(
    "artifact", ("artifact_repository", "release_repository", "connector_repository", "connector_registry"),
)
