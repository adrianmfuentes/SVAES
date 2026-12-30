from typing import Protocol

from features.verification.domain.verification_result import VerificationResult
from shared.domain.enums import ReleaseStatus


class IVerificationOutcomeStore(Protocol):
    async def save(
        self, result: VerificationResult, status: ReleaseStatus, task_id: str
    ) -> VerificationResult | None:
        """Devuelve None, sin guardar nada, si la release ya no espera esta verificación."""
