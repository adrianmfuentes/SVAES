"""Datos de proyectos, entregas y verificaciones que consumen los informes."""
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional, Protocol
from uuid import UUID

from shared.domain.enums import ReleaseStatus, VerdictType


@dataclass(frozen=True)
class ReportedProject:
    id: UUID


@dataclass(frozen=True)
class ReportedRelease:
    id: UUID
    name: str
    version: str
    status: ReleaseStatus


@dataclass(frozen=True)
class ReportedResult:
    id: UUID
    release_id: UUID
    verdict: VerdictType
    rule_results: list
    executed_at: Optional[datetime]
    duration_ms: int


class IProjectSource(Protocol):
    async def get_by_id(self, project_id: UUID) -> Optional[ReportedProject]: ...


class IReleaseSource(Protocol):
    async def get_by_id(self, release_id: UUID) -> Optional[ReportedRelease]: ...

    async def list_by_project(self, project_id: UUID) -> List[ReportedRelease]: ...

    async def list_by_organization(self, organization_id: UUID) -> List[ReportedRelease]: ...


class IResultSource(Protocol):
    async def find_by_id(self, result_id: UUID) -> Optional[ReportedResult]: ...

    async def find_by_release(self, release_id: UUID) -> List[ReportedResult]: ...


class IVerificationResultLookup(Protocol):
    async def get_verification_result(self, release_id: UUID, result_id: UUID) -> Optional[object]:
        """Resultado de esa entrega; rechaza la entrega inexistente o el resultado ajeno."""
