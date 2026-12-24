from collections.abc import Callable

from sqlalchemy.ext.asyncio import AsyncSession

from features.projects_releases.application.ports.i_release_repository import IReleaseRepository
from features.verification.domain.verification_result import VerificationResult
from features.verification.infrastructure.persistence.verification_result_repository import SqlVerificationResultRepository
from shared.domain.enums import ReleaseStatus
from shared.infrastructure.database.get_async_session import AsyncSessionLocal
from shared.infrastructure.sql_unit_of_work import SqlUnitOfWork


class SqlVerificationOutcomeStore:
    def __init__(self, release_repository: Callable[[AsyncSession], IReleaseRepository]) -> None:
        self._release_repository = release_repository

    async def save(
        self, result: VerificationResult, status: ReleaseStatus, task_id: str
    ) -> VerificationResult | None:
        session = AsyncSessionLocal()
        async with SqlUnitOfWork(session).transaction():
            releases = self._release_repository(session)
            if not await releases.complete_verification(result.release_id, task_id, status):
                return None
            return await SqlVerificationResultRepository(session).save(result)
