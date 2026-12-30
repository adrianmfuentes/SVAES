from typing import List
from uuid import UUID

from features.verification.application.ports.i_profile_repository import IProfileRepository
from features.verification.domain.verification_profile import VerificationProfile


class ListProfiles:
    """Lista los perfiles de una organización."""

    def __init__(self, profile_repository: IProfileRepository) -> None:
        self._profile_repo = profile_repository

    async def execute(
        self, organization_id: UUID, skip: int = 0, limit: int = 50
    ) -> List[VerificationProfile]:
        return await self._profile_repo.list_by_organization(organization_id, skip=skip, limit=limit)
