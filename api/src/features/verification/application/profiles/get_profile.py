from typing import Optional
from uuid import UUID

from features.verification.application.ports.i_profile_repository import IProfileRepository
from features.verification.domain.verification_profile import VerificationProfile


class GetProfile:
    """Consulta un perfil de verificación."""

    def __init__(self, profile_repository: IProfileRepository) -> None:
        self._profile_repo = profile_repository

    async def execute(self, profile_id: UUID) -> Optional[VerificationProfile]:
        return await self._profile_repo.get_by_id(profile_id)
