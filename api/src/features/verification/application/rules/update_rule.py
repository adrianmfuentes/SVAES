import logging
from typing import Optional
from uuid import UUID, uuid4

from features.verification.application.ports.i_profile_repository import IProfileRepository
from features.verification.application.ports.i_verification_rule_repository import IVerificationRuleRepository
from features.verification.domain.verification_rule import VerificationRule
from shared.domain.enums import SeverityType
from shared.domain.exceptions import EntityNotFoundError, ValidationError
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent
from features.verification.application.rules.rule_params import validate_rule_params


_log = logging.getLogger(__name__)


class UpdateRule:
    """Modifica una regla de un perfil."""

    def __init__(
        self,
        profile_repository: IProfileRepository,
        rule_repository: IVerificationRuleRepository,
        *,
        audit_logger: IAuditLogger,
    ) -> None:
        self._profile_repo = profile_repository
        self._rule_repo = rule_repository
        self._audit_logger = audit_logger

    async def execute(
        self,
        rule_id: UUID,
        severity: Optional[SeverityType] = None,
        connector_instance_id: Optional[UUID] = None,
        params: Optional[dict] = None,
        display_order: Optional[int] = None,
        is_active: Optional[bool] = None,
        requested_by: Optional[UUID] = None,
    ) -> VerificationRule:
        rule = await self._rule_repo.get_by_id(rule_id)
        if not rule:
            raise EntityNotFoundError(f"Regla no encontrada: {rule_id}")
        profile = await self._profile_repo.get_by_id(rule.profile_id)
        if profile and profile.is_default:
            raise ValidationError("No se pueden modificar reglas del perfil por defecto.")
        if params is not None:
            validate_rule_params(rule.rule_template, params)
        if severity is not None:
            rule.severity = severity
        if connector_instance_id is not None:
            rule.connector_instance_id = connector_instance_id
        if params is not None:
            rule.params = params
        if display_order is not None:
            rule.display_order = display_order
        if is_active is not None:
            rule.is_active = is_active

        updated = await self._rule_repo.update(rule)
        self._audit_logger.log(AuditEntry(
            event=AuditEvent.RULE_UPDATED,
            user_id=uuid4(),
            organization_id=None,
            resource_type="rule",
            resource_id=rule_id,
            details={"template": updated.rule_template},
        ))
        _log.info("Rule updated: id=%s", rule_id)
        return updated
