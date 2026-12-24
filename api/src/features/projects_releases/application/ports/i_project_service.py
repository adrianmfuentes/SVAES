from abc import ABC, abstractmethod
from typing import List, Optional
from uuid import UUID

from features.projects_releases.domain.project import Project


class IProjectService(ABC):
    @abstractmethod
    async def create_project(
        self,
        organization_id: UUID,
        name: str,
        description: str,
        profile_id: UUID,
    ) -> Project:
        pass

    @abstractmethod
    async def list_accessible_projects(
        self,
        user_id: UUID,
        skip: int = 0,
        limit: int = 50,
    ) -> List[Project]:
        pass

    @abstractmethod
    async def list_projects(
        self,
        organization_id: UUID,
        skip: int = 0,
        limit: int = 50,
    ) -> List[Project]:
        pass

    @abstractmethod
    async def get_project(self, project_id: UUID) -> Optional[Project]:
        pass

    @abstractmethod
    async def update_project(
        self,
        project_id: UUID,
        name: Optional[str] = None,
        description: Optional[str] = None,
        profile_id: Optional[UUID] = None,
    ) -> Project:
        pass

    @abstractmethod
    async def archive_project(self, project_id: UUID) -> Project:
        pass

    @abstractmethod
    async def unarchive_project(self, project_id: UUID) -> Project:
        pass
