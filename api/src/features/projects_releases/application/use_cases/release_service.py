import logging
import re
from typing import Optional
from uuid import UUID, uuid4
from features.projects_releases.application.ports.i_release_service import IReleaseService
from features.projects_releases.application.ports.i_release_repository import IReleaseRepository
from features.projects_releases.application.ports.i_project_repository import IProjectRepository
from features.projects_releases.application.ports.i_project_directories import IProfileCatalog
from features.projects_releases.domain.release import FROZEN_STATUSES, VERDICT_STATUSES, Release
from features.projects_releases.domain.artifact import Artifact
from shared.domain.enums import ReleaseStatus
from shared.domain.exceptions import ValidationError
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent

_log = logging.getLogger(__name__)

class CreateReleaseUseCase(IReleaseService):
    def __init__(
        self,
        release_repository: IReleaseRepository,
        project_repository: IProjectRepository,
        profile_repository: IProfileCatalog,
        *,
        audit_logger: IAuditLogger,
    ):
        self.release_repository = release_repository
        self.project_repository = project_repository
        self.profile_repository = profile_repository
        self._audit_logger = audit_logger
        
    async def create_release(
        self,
        name: str,
        version: str,
        project_id: UUID,
        user_id: UUID,
        description: str = "",
        profile_id: Optional[UUID] = None,
    ) -> Release:
        if not self._is_valid_semver(version):
            raise ValidationError("La versión debe cumplir SemVer 2.0.0")

        project = await self.project_repository.get_by_id(project_id)
        if not project:
            raise ValidationError("El proyecto indicado no existe.")
        if project.is_archived:
            raise ValidationError("No se puede crear una entrega en un proyecto archivado.")

        resolved_profile_id = profile_id if profile_id is not None else project.profile_id

        if resolved_profile_id is not None:
            profile = await self.profile_repository.get_by_id(resolved_profile_id)
            if not profile:
                raise ValidationError("El perfil de verificación asociado al proyecto no existe.")

        new_release = Release(
            name=name,
            version=version,
            project_id=project_id,
            profile_id=resolved_profile_id,
            created_by=user_id,
            status=ReleaseStatus.BORRADOR
        )

        await self.release_repository.create(new_release)

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.RELEASE_CREATED,
            user_id=user_id,
            organization_id=project.organization_id,
            resource_type="release",
            resource_id=new_release.id,
            details={"name": name, "version": version},
        ))
        _log.info("Release created: id=%s project=%s", new_release.id, project_id)

        return new_release
           

    async def get_release(self, release_id: UUID) -> Release | None:
        return await self.release_repository.get_by_id(release_id)
    

    async def list_releases(self, project_id: UUID, skip: int = 0, limit: int = 50) -> list[Release]:
        return await self.release_repository.list_by_project(project_id, skip, limit)
    

    async def update_release(
        self,
        release_id: UUID,
        name: Optional[str] = None,
        version: Optional[str] = None,
        description: Optional[str] = None,
        status: Optional[ReleaseStatus] = None,
    ) -> Release:
        release = await self.release_repository.get_by_id(release_id)
        if not release:
            raise ValidationError("No se encontró el release para actualizar.")
        if release.status in FROZEN_STATUSES:
            raise ValidationError("No se puede modificar una release en verificación o archivada.")
        if version is not None:
            if not self._is_valid_semver(version):
                raise ValidationError("La versión debe cumplir SemVer 2.0.0")
            if version != str(release.version) and release.status in VERDICT_STATUSES:
                release.status = ReleaseStatus.PENDIENTE
            release.version = version
        if name is not None:
            release.name = name
        if description is not None:
            release.description = description
        if status is not None:
            _MANUAL_ALLOWED = {ReleaseStatus.BORRADOR, ReleaseStatus.PENDIENTE, ReleaseStatus.ARCHIVADA}
            if status not in _MANUAL_ALLOWED:
                raise ValidationError(
                    f"El estado '{status.value}' solo puede ser asignado por el motor de verificación."
                )
            release.status = status
        await self.release_repository.update(release)
        return release

    async def update_status(self, release_id: UUID, status: ReleaseStatus) -> Release:
        current = await self.release_repository.get_by_id(release_id)
        if current and current.status == ReleaseStatus.EN_VERIFICACION:
            raise ValidationError("Cancela la verificación en curso antes de cambiar el estado.")
        release = await self.release_repository.update_status(release_id, status)
        if not release:
            raise ValidationError("No se encontró el release para actualizar su estado.")
        return release
    
    
    async def list_artifacts(self, release_id: UUID, skip: int = 0, limit: int = 100) -> list[Artifact]:
        release = await self.release_repository.get_by_id(release_id)
        if not release:
            raise ValidationError("No se encontró el release para listar sus artifacts.")
        return release.artifacts[skip:skip+limit]
    

    async def delete_release(self, release_id: UUID) -> None:
        release = await self.release_repository.get_by_id(release_id)
        if not release:
            raise ValidationError("No se encontró el release para eliminar.")
        await self.release_repository.delete(release_id)

    async def list_org_releases(self, organization_id: Optional[UUID] = None) -> list[Release]:
        return await self.release_repository.list_by_organization(organization_id)

    async def restore_release(self, release_id: UUID) -> None:
        release = await self.release_repository.get_by_id(release_id)
        if not release:
            raise ValidationError("No se encontró el release para restaurar.")
        if release.status != ReleaseStatus.ARCHIVADA:
            raise ValidationError("Solo se pueden restaurar releases archivadas.")
        release.status = ReleaseStatus.BORRADOR
        await self.release_repository.update(release)
        _log.info("Release restored: id=%s", release_id)

    ## -- Helpers ---

    _SEMVER = r'^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)'
    _PRE_RELEASE = r'(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?'
    _BUILD = r'(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?'
    _SEMVER_RE = rf'^{_SEMVER}{_PRE_RELEASE}{_BUILD}$'

    def _is_valid_semver(self, version: str) -> bool:
        return re.match(self._SEMVER_RE, version) is not None