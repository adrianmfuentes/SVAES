from abc import ABC, abstractmethod
from typing import Dict, Any
from features.verification.domain.verification_result import VerificationResult
from features.projects_releases.domain.release import Release
from features.verification.domain.verification_profile import VerificationProfile

class IVerificationEngine(ABC):
    @abstractmethod
    async def execute_verification(
        self,
        release: Release,
        profile: VerificationProfile,
        artifacts_data: list[Dict[str, Any]],
        fetch_errors: list[Dict[str, Any]] | None = None,
        unavailable_rule_ids: set[str] | None = None,
    ) -> VerificationResult:
        """El veredicto lo calcula solo el motor, con toda la evidencia."""

    @abstractmethod
    async def health_check(self) -> bool:
        pass
