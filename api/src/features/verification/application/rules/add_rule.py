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


class AddRule:
    """Añade una regla a un perfil."""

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
        profile_id: UUID,
        rule_template: str,
        severity: SeverityType = SeverityType.HIGH,
        connector_instance_id: Optional[UUID] = None,
        params: Optional[dict] = None,
        display_order: int = 0,
        requested_by: Optional[UUID] = None,
    ) -> VerificationRule:
        profile = await self._profile_repo.get_by_id(profile_id)
        if not profile:
            raise EntityNotFoundError(f"Perfil no encontrado: {profile_id}")
        if profile.is_default:
            raise ValidationError("No se pueden agregar reglas al perfil por defecto.")
        validate_rule_params(rule_template, params or {})

        rule = VerificationRule(
            profile_id=profile_id,
            rule_template=rule_template,
            severity=severity,
            params=params or {},
            connector_instance_id=connector_instance_id,
            display_order=display_order,
        )
        created = await self._rule_repo.create(rule)
        self._audit_logger.log(AuditEntry(
            event=AuditEvent.RULE_CREATED,
            user_id=uuid4(),
            organization_id=profile.organization_id,
            resource_type="rule",
            resource_id=created.id,
            details={"template": rule_template, "severity": severity.value},
        ))
        _log.info("Rule added: profile=%s template=%s", profile_id, rule_template)
        return created
