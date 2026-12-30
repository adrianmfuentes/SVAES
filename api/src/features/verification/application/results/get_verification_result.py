from typing import Optional
from uuid import UUID

from features.verification.application.ports.i_verification_result_repository import IVerificationResultRepository
from features.verification.application.ports.i_release_gateway import IReleaseGateway
from features.verification.domain.verification_result import VerificationResult
from shared.domain.exceptions import ValidationError
from features.verification.application.messages import RELEASE_NOT_FOUND


class GetVerificationResult:
    """Consulta un resultado de verificación de una entrega."""

    def __init__(
        self,
        release_repository: IReleaseGateway,
        verification_repository: IVerificationResultRepository,
    ) -> None:
        self._release_repo = release_repository
        self._verification_repo = verification_repository

    async def execute(
        self, release_id: UUID, result_id: UUID
    ) -> Optional[VerificationResult]:
        release = await self._release_repo.get_by_id(release_id)
        if not release:
            raise ValidationError(RELEASE_NOT_FOUND)

        result = await self._verification_repo.find_by_id(result_id)
        if result and result.release_id != release_id:
            raise ValidationError("Resultado no pertenece a esta release")
        return result
