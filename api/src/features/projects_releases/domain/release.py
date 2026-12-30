import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional
import uuid
from shared.domain.enums import ReleaseStatus

# Estados en los que ni la release ni sus artefactos admiten cambios.
FROZEN_STATUSES = (ReleaseStatus.EN_VERIFICACION, ReleaseStatus.ARCHIVADA)
# Estados con un veredicto que deja de valer si cambia lo que se verificó.
VERDICT_STATUSES = (
    ReleaseStatus.VALIDA,
    ReleaseStatus.NO_VALIDA,
    ReleaseStatus.CON_ADVERTENCIAS,
    ReleaseStatus.INCOMPLETA,
)

@dataclass
class Release:
    name: str
    project_id: uuid.UUID
    profile_id: uuid.UUID
    version: str
    created_by: uuid.UUID
    description: str = ""
    status: ReleaseStatus = ReleaseStatus.BORRADOR
    id: uuid.UUID = field(default_factory=uuid.uuid4)
    artifacts: list = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    organization_id: Optional[uuid.UUID] = None
    organization_name: Optional[str] = None
    project_name: Optional[str] = None
    pending_task_id: Optional[str] = None
    previous_status: Optional[ReleaseStatus] = None


_SEMVER = r'^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)'
_PRE_RELEASE = r'(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?'
_BUILD = r'(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?'
_SEMVER_RE = rf'^{_SEMVER}{_PRE_RELEASE}{_BUILD}$'


def is_valid_semver(version: str) -> bool:
    """La versión cumple SemVer 2.0.0."""
    return re.match(_SEMVER_RE, version) is not None
