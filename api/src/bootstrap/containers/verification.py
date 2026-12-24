from __future__ import annotations

from bootstrap.adapters.verification import (
    TeamNotifications,
    VerifiableReleases,
    VerificationConnectors,
    VerificationRecipients,
)
from bootstrap.repositories import (
    get_connector_registry,
    get_connector_repository,
    get_notification_repository,
    get_profile_repository,
    get_release_repository,
    get_rule_repository,
    get_task_queue,
    get_template_repository,
    get_user_repository,
    get_verification_result_repository,
)
from croniter import croniter
from features.notifications.infrastructure.gateways.outbound_webhook_sender import OUTBOUND_CHANNEL_TYPES, send_outbound_notification
from features.projects_releases.infrastructure.persistence.release_repository import SqlReleaseRepository
from features.verification.application.results.notify_result import NotifyResult
from features.verification.application.execution.run_verification import RunVerification
from features.verification.application.execution.cancel_verification import CancelVerification
from features.verification.application.execution.fetch_release_artifacts import FetchReleaseArtifacts
from features.verification.application.execution.get_task_status import GetTaskStatus
from features.verification.application.execution.launch_verification import LaunchVerification
from features.verification.application.profiles.create_profile import CreateProfile
from features.verification.application.profiles.delete_profile import DeleteProfile
from features.verification.application.profiles.get_profile import GetProfile
from features.verification.application.profiles.list_profiles import ListProfiles
from features.verification.application.profiles.update_profile import UpdateProfile
from features.verification.application.results.get_verification_history import GetVerificationHistory
from features.verification.application.results.get_verification_result import GetVerificationResult
from features.verification.application.rules.add_rule import AddRule
from features.verification.application.rules.delete_rule import DeleteRule
from features.verification.application.rules.reload_custom_rules import ReloadCustomRules
from features.verification.application.rules.update_rule import UpdateRule
from features.verification.application.templates.archive_template import ArchiveTemplate
from features.verification.application.templates.clone_template import CloneTemplate
from features.verification.application.templates.create_template import CreateTemplate
from features.verification.application.templates.get_template import GetTemplate
from features.verification.application.templates.list_templates import ListTemplates
from features.verification.application.templates.update_template import UpdateTemplate
from features.verification.infrastructure.gateways.http_rule_engine_client import HttpRuleEngineClient
from features.verification.infrastructure.persistence.verification_outcome_store import SqlVerificationOutcomeStore
from shared.infrastructure.audit_db import get_audit_logger
from shared.infrastructure.config import get_settings
from shared.infrastructure.fernet_encryptor import create_credential_encryptor
from shared.infrastructure.smtp_mailer import email_service
from shared.infrastructure.system_clock import SystemClock


def build_launch_verification() -> LaunchVerification:
    return LaunchVerification(
        VerifiableReleases(get_release_repository()),
        get_task_queue(),
        audit_logger=get_audit_logger(),
    )


def build_cancel_verification() -> CancelVerification:
    return CancelVerification(VerifiableReleases(get_release_repository()), get_task_queue())


def build_fetch_release_artifacts() -> FetchReleaseArtifacts:
    return FetchReleaseArtifacts(
        VerifiableReleases(get_release_repository()),
        get_connector_registry(),
        VerificationConnectors(get_connector_repository()),
        credential_encryptor=create_credential_encryptor(),
    )


def build_get_task_status() -> GetTaskStatus:
    return GetTaskStatus(get_task_queue())


def build_get_verification_result() -> GetVerificationResult:
    return GetVerificationResult(
        VerifiableReleases(get_release_repository()),
        get_verification_result_repository(),
    )


def build_get_verification_history() -> GetVerificationHistory:
    return GetVerificationHistory(
        VerifiableReleases(get_release_repository()),
        get_verification_result_repository(),
    )


def build_create_template() -> CreateTemplate:
    return CreateTemplate(
        get_template_repository(),
        get_profile_repository(),
        audit_logger=get_audit_logger(),
    )


def build_list_templates() -> ListTemplates:
    return ListTemplates(get_template_repository())


def build_get_template() -> GetTemplate:
    return GetTemplate(get_template_repository())


def build_update_template() -> UpdateTemplate:
    return UpdateTemplate(get_template_repository(), audit_logger=get_audit_logger())


def build_archive_template() -> ArchiveTemplate:
    return ArchiveTemplate(get_template_repository(), audit_logger=get_audit_logger())


def build_clone_template() -> CloneTemplate:
    return CloneTemplate(get_template_repository(), audit_logger=get_audit_logger())


def build_create_profile() -> CreateProfile:
    return CreateProfile(get_profile_repository(), audit_logger=get_audit_logger())


def build_update_profile() -> UpdateProfile:
    return UpdateProfile(
        get_profile_repository(),
        audit_logger=get_audit_logger(),
        schedule_is_valid=croniter.is_valid,
    )


def build_get_profile() -> GetProfile:
    return GetProfile(get_profile_repository())


def build_list_profiles() -> ListProfiles:
    return ListProfiles(get_profile_repository())


def build_delete_profile() -> DeleteProfile:
    return DeleteProfile(get_profile_repository(), audit_logger=get_audit_logger())


def build_add_rule() -> AddRule:
    return AddRule(get_profile_repository(), get_rule_repository(), audit_logger=get_audit_logger())


def build_update_rule() -> UpdateRule:
    return UpdateRule(get_profile_repository(), get_rule_repository(), audit_logger=get_audit_logger())


def build_delete_rule() -> DeleteRule:
    return DeleteRule(get_profile_repository(), get_rule_repository())


def build_reload_custom_rules() -> ReloadCustomRules:
    return ReloadCustomRules(get_rule_repository())


def build_run_verification() -> RunVerification:
    settings = get_settings()
    notify = NotifyResult(
        users=VerificationRecipients(get_user_repository()),
        notifications=TeamNotifications(get_notification_repository()),
        send=send_outbound_notification,
        mailer=email_service,
        outbound_channels=OUTBOUND_CHANNEL_TYPES,
        app_base_url=settings.app_base_url,
    )
    return RunVerification(
        releases=VerifiableReleases(get_release_repository()),
        outcomes=SqlVerificationOutcomeStore(lambda session: VerifiableReleases(SqlReleaseRepository(session))),
        profiles=get_profile_repository(),
        connectors=VerificationConnectors(get_connector_repository()),
        registry=get_connector_registry(),
        encryptor=create_credential_encryptor(),
        engine=HttpRuleEngineClient(settings.engine_url, settings.engine_api_key),
        clock=SystemClock(),
        notify=notify.execute,
    )
