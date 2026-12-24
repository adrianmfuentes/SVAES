from abc import ABC, abstractmethod
from typing import Optional, List
import uuid
from features.projects_releases.domain.release import Release
from features.projects_releases.domain.artifact import Artifact
from shared.domain.enums import ReleaseStatus

class IReleaseRepository(ABC):
    @abstractmethod
    async def create(self, release: Release) -> None:
        pass

    @abstractmethod
    async def get_by_id(self, release_id: uuid.UUID) -> Optional[Release]:
        pass

    @abstractmethod
    async def list_by_project(
        self, project_id: uuid.UUID, skip: int = 0, limit: int = 50
    ) -> List[Release]:
        pass

    @abstractmethod
    async def list_by_organization(
        self, organization_id: Optional[uuid.UUID] = None, skip: int = 0, limit: int = 200
    ) -> List[Release]:
        pass

    @abstractmethod
    async def list_by_profile(
        self, profile_id: uuid.UUID, statuses: Optional[List[ReleaseStatus]] = None
    ) -> List[Release]:
        pass

    @abstractmethod
    async def update(self, release: Release) -> Release:
        pass

    @abstractmethod
    async def update_status(
        self, release_id: uuid.UUID, status: ReleaseStatus
    ) -> Optional[Release]:
        pass

    @abstractmethod
    async def complete_verification(
        self, release_id: uuid.UUID, task_id: str, status: ReleaseStatus
    ) -> bool:
        """Aplica el veredicto solo si la release sigue verificándose con esa tarea."""

    @abstractmethod
    async def update_pending_task(
        self,
        release_id: uuid.UUID,
        task_id: Optional[str],
        previous_status: Optional[ReleaseStatus] = None,
    ) -> None:
        pass

    @abstractmethod
    async def get_id_by_pending_task(self, task_id: str) -> Optional[uuid.UUID]:
        pass

    @abstractmethod
    async def delete(self, release_id: uuid.UUID) -> None:
        pass

    @abstractmethod
    async def get_artifact_by_id(self, artifact_id: uuid.UUID) -> Optional[Artifact]:
        pass

    @abstractmethod
    async def delete_artifact(self, artifact_id: uuid.UUID) -> None:
        pass
