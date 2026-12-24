from typing import List
from uuid import UUID

from features.verification.application.ports.i_profile_repository import IProfileRepository
from features.verification.application.ports.i_verification_rule_repository import IVerificationRuleRepository
from features.verification.domain.verification_rule import VerificationRule
from shared.domain.exceptions import EntityNotFoundError


class ReorderRules:
    """Cambia el orden de las reglas de un perfil."""

    def __init__(self, profile_repository: IProfileRepository, rule_repository: IVerificationRuleRepository) -> None:
        self._profile_repo = profile_repository
        self._rule_repo = rule_repository

    async def execute(self, profile_id: UUID, rule_ids: List[UUID]) -> List[VerificationRule]:
        profile = await self._profile_repo.get_by_id(profile_id)
        if not profile:
            raise EntityNotFoundError(f"Perfil no encontrado: {profile_id}")

        rules = []
        for idx, rule_id in enumerate(rule_ids):
            rule = await self._rule_repo.get_by_id(rule_id)
            if rule and rule.profile_id == profile_id:
                rule.display_order = idx
                rules.append(await self._rule_repo.update(rule))

        return rules
