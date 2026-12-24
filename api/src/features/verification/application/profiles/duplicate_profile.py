from typing import Optional
from uuid import UUID, uuid4

from features.verification.application.ports.i_profile_repository import IProfileRepository
from features.verification.application.ports.i_verification_rule_repository import IVerificationRuleRepository
from features.verification.domain.verification_profile import VerificationProfile
from features.verification.domain.verification_rule import VerificationRule
from shared.domain.exceptions import EntityNotFoundError


class DuplicateProfile:
    """Copia un perfil con sus reglas."""

    def __init__(self, profile_repository: IProfileRepository, rule_repository: IVerificationRuleRepository) -> None:
        self._profile_repo = profile_repository
        self._rule_repo = rule_repository

    async def execute(
        self, profile_id: UUID, new_name: str, requested_by: Optional[UUID] = None
    ) -> VerificationProfile:
        original = await self._profile_repo.get_by_id(profile_id)
        if not original:
            raise EntityNotFoundError(f"Perfil no encontrado: {profile_id}")

        new_profile = VerificationProfile(
            id=uuid4(),
            organization_id=original.organization_id,
            name=new_name,
            description=original.description,
            is_default=False,
            rules=[],
        )
        created = await self._profile_repo.create(new_profile)

        for rule in original.rules:
            new_rule = VerificationRule(
                profile_id=created.id,
                rule_template=rule.rule_template,
                severity=rule.severity,
                params=rule.params,
                connector_instance_id=rule.connector_instance_id,
                display_order=rule.display_order,
                is_active=rule.is_active,
            )
            await self._rule_repo.create(new_rule)

        duplicated = await self._profile_repo.get_by_id(created.id)
        if not duplicated:
            raise EntityNotFoundError(f"Perfil no encontrado: {created.id}")
        return duplicated
