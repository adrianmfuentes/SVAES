from typing import List, Optional
from uuid import UUID

from features.verification.application.ports.i_verification_result_repository import IVerificationResultRepository
from features.verification.application.ports.i_release_gateway import IReleaseGateway
from features.verification.domain.verification_result import VerificationResult
from shared.domain.exceptions import ValidationError
from features.verification.application.messages import RELEASE_NOT_FOUND


class GetVerificationHistory:
    """Historial de verificaciones de una entrega."""

    def __init__(
        self,
        release_repository: IReleaseGateway,
        verification_repository: IVerificationResultRepository,
    ) -> None:
        self._release_repo = release_repository
        self._verification_repo = verification_repository

    async def execute(self, release_id: UUID, skip: int = 0, limit: Optional[int] = None) -> List[VerificationResult]:
        release = await self._release_repo.get_by_id(release_id)
        if not release:
            raise ValidationError(RELEASE_NOT_FOUND)
        return await self._verification_repo.find_by_release(release_id, skip, limit)
