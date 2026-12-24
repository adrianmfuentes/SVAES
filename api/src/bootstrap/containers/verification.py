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
from features.verification.application.ports.i_profile_service import IProfileService
from features.verification.application.ports.i_rules_service import IRulesService
from features.verification.application.ports.i_task_service import ITaskService
from features.verification.application.ports.i_template_service import ITemplateService
from features.verification.application.ports.i_verification_service import IVerificationService
from features.verification.application.use_cases.notify_result import NotifyResult
from features.verification.application.use_cases.profile_service import ProfileService
from features.verification.application.use_cases.rules_service import RulesService
from features.verification.application.use_cases.run_verification import RunVerification
from features.verification.application.use_cases.task_service import TaskService
from features.verification.application.use_cases.template_service import TemplateService
from features.verification.application.use_cases.verification_service import VerificationService
from features.verification.infrastructure.gateways.http_rule_engine_client import HttpRuleEngineClient
from features.verification.infrastructure.persistence.verification_outcome_store import SqlVerificationOutcomeStore
from shared.infrastructure.audit_db import get_audit_logger
from shared.infrastructure.config import get_settings
from shared.infrastructure.fernet_encryptor import create_credential_encryptor
from shared.infrastructure.smtp_mailer import email_service
from shared.infrastructure.system_clock import SystemClock


def get_verification_service() -> IVerificationService:
    return VerificationService(
        release_repository=VerifiableReleases(get_release_repository()),
        verification_repository=get_verification_result_repository(),
        task_queue=get_task_queue(),
        connector_registry=get_connector_registry(),
        connector_repository=VerificationConnectors(get_connector_repository()),
        credential_encryptor=create_credential_encryptor(),
        audit_logger=get_audit_logger(),
    )


def get_profile_service() -> IProfileService:
    return ProfileService(
        profile_repository=get_profile_repository(),
        rule_repository=get_rule_repository(),
        audit_logger=get_audit_logger(),
        schedule_is_valid=croniter.is_valid,
    )


def get_task_service() -> ITaskService:
    return TaskService(
        task_queue=get_task_queue(),
    )


def get_template_service() -> ITemplateService:
    template_repo = get_template_repository()
    profile_repo = get_profile_repository()
    return TemplateService(
        template_repository=template_repo,
        profile_repository=profile_repo,
        audit_logger=get_audit_logger(),
    )


def get_run_verification() -> RunVerification:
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


def get_rules_service() -> IRulesService:
    return RulesService(rule_repository=get_rule_repository())
