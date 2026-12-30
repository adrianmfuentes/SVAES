from uuid import UUID

from features.verification.application.ports.i_profile_repository import IProfileRepository
from features.verification.application.ports.i_verification_rule_repository import IVerificationRuleRepository
from shared.domain.exceptions import EntityNotFoundError, ValidationError


class DeleteRule:
    """Elimina una regla de un perfil."""

    def __init__(self, profile_repository: IProfileRepository, rule_repository: IVerificationRuleRepository) -> None:
        self._profile_repo = profile_repository
        self._rule_repo = rule_repository

    async def execute(self, rule_id: UUID, requested_by: UUID) -> None:
        rule = await self._rule_repo.get_by_id(rule_id)
        if not rule:
            raise EntityNotFoundError(f"Regla no encontrada: {rule_id}")
        profile = await self._profile_repo.get_by_id(rule.profile_id)
        if profile and profile.is_default:
            raise ValidationError("No se pueden eliminar reglas del perfil por defecto.")
        await self._rule_repo.delete(rule_id)
