from features.projects_releases.application.ports.i_release_repository import IReleaseRepository
from features.projects_releases.domain.artifact import Artifact
from features.projects_releases.domain.release import Release
from shared.domain.enums import ReleaseStatus
from shared.domain.exceptions import EntityNotFoundError, DuplicateEntityError
from sqlalchemy import or_, update
from sqlalchemy.future import select
from sqlalchemy.exc import IntegrityError
from shared.infrastructure.database.models import ArtifactModel, ReleaseModel
from shared.infrastructure.database.get_async_session import AsyncSessionLocal
from shared.infrastructure.database.repository_session import repository_session, persist_repository_changes
from sqlalchemy.ext.asyncio import AsyncSession
from features.projects_releases.infrastructure.persistence.artifact_repository import _artifact_from_row
import uuid
from typing import Optional, cast
from shared.infrastructure.database.models.project_model import ProjectModel
from shared.infrastructure.database.models.organization_model import OrganizationModel

_RELEASE_NOT_FOUND = "Release no encontrada"


class SqlReleaseRepository(IReleaseRepository):
    def __init__(self, session: AsyncSession | None = None) -> None:
        self._session = session


    def _release_from_row(self, row) -> Release:
        return Release(
            id=uuid.UUID(str(row.id)),
            name=str(row.name),
            version=str(row.version),
            project_id=uuid.UUID(str(row.project_id)),
            status=ReleaseStatus(row.status),
            profile_id=cast(uuid.UUID, uuid.UUID(str(row.profile_id)) if row.profile_id else None),
            created_by=cast(uuid.UUID, uuid.UUID(str(row.created_by)) if row.created_by else None),
            created_at=row.created_at,
            pending_task_id=row.pending_task_id,
            previous_status=ReleaseStatus(row.previous_status) if row.previous_status else None,
        )

    async def create(self, release: Release) -> None:
        async with AsyncSessionLocal() as session:
            release_model = ReleaseModel(
                id=release.id,
                name=release.name,
                version=release.version,
                project_id=release.project_id,
                status=release.status,
                profile_id=uuid.UUID(str(getattr(release, 'profile_id'))) if getattr(release, 'profile_id', None) is not None else None,
                created_by=getattr(release, 'created_by', None)
            )
            session.add(release_model)
            try:
                await session.commit()
            except IntegrityError as exc:
                await session.rollback()
                orig = str(exc.orig)
                if "project_id" in orig and "version" in orig:
                    raise DuplicateEntityError("Ya existe una entrega con esa versión en este proyecto.")
                raise
            await session.refresh(release_model)


    async def get_by_id(self, release_id: uuid.UUID) -> Optional[Release]:
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(ReleaseModel).where(ReleaseModel.id == release_id))
            release_row = result.scalar_one_or_none()
            if not release_row:
                return None
            proj_result = await session.execute(
                select(ProjectModel.organization_id, ProjectModel.name)
                .where(ProjectModel.id == release_row.project_id)
            )
            proj_row = proj_result.one_or_none()
            org_id = proj_row.organization_id if proj_row else None
            project_name = proj_row.name if proj_row else None
            org_name = None
            if org_id:
                org_result = await session.execute(
                    select(OrganizationModel.name).where(OrganizationModel.id == org_id)
                )
                org_name = org_result.scalar_one_or_none()
            release = self._release_from_row(release_row)
            release.organization_id = uuid.UUID(str(org_id)) if org_id else None
            release.organization_name = org_name
            release.project_name = project_name
            artifact_result = await session.execute(
                select(ArtifactModel).where(ArtifactModel.release_id == release_id)
            )
            release.artifacts = [_artifact_from_row(row) for row in artifact_result.scalars().all()]
            return release


    async def list_by_project(
        self, project_id: uuid.UUID, skip: int = 0, limit: int = 50
    ) -> list[Release]:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(ReleaseModel)
                .where(ReleaseModel.project_id == project_id)
                .order_by(ReleaseModel.created_at, ReleaseModel.id)
                .offset(skip)
                .limit(limit)
            )
            release_rows = result.scalars().all()
            return [self._release_from_row(row) for row in release_rows]


    async def list_by_organization(
        self, organization_id: Optional[uuid.UUID] = None, skip: int = 0, limit: int = 200
    ) -> list[Release]:
        async with AsyncSessionLocal() as session:
            stmt = (
                select(ReleaseModel)
                .join(ProjectModel, ReleaseModel.project_id == ProjectModel.id)
            )
            if organization_id is not None:
                stmt = stmt.where(ProjectModel.organization_id == organization_id)
            stmt = stmt.order_by(ReleaseModel.created_at.desc(), ReleaseModel.id).offset(skip).limit(limit)
            result = await session.execute(stmt)
            return [self._release_from_row(row) for row in result.scalars().all()]


    async def list_by_profile(
        self, profile_id: uuid.UUID, statuses: Optional[list[ReleaseStatus]] = None
    ) -> list[Release]:
        async with AsyncSessionLocal() as session:
            stmt = select(ReleaseModel).where(ReleaseModel.profile_id == profile_id)
            if statuses:
                stmt = stmt.where(ReleaseModel.status.in_([s.value for s in statuses]))
            result = await session.execute(stmt)
            return [self._release_from_row(row) for row in result.scalars().all()]


    async def update(self, release: Release) -> Release:
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(ReleaseModel).where(ReleaseModel.id == release.id))
            release_row = result.scalar_one_or_none()
            if not release_row:
                raise EntityNotFoundError(_RELEASE_NOT_FOUND)

            setattr(release_row, "name", str(release.name))
            setattr(release_row, "version", str(release.version))
            setattr(release_row, "status", release.status.value if hasattr(release.status, 'value') else release.status)
            setattr(release_row, "profile_id", uuid.UUID(str(release.profile_id)) if release.profile_id else None)
            setattr(release_row, "created_by", uuid.UUID(str(release.created_by)) if release.created_by else None)

            await session.commit()
            await session.refresh(release_row)
            return self._release_from_row(release_row)


    async def update_status(
        self, release_id: uuid.UUID, status: ReleaseStatus
    ) -> Optional[Release]:
        async with repository_session(self._session, AsyncSessionLocal) as session:
            result = await session.execute(select(ReleaseModel).where(ReleaseModel.id == release_id))
            release_row = result.scalar_one_or_none()
            if not release_row:
                return None

            setattr(release_row, "status", status.value if hasattr(status, 'value') else status)

            await persist_repository_changes(session, in_transaction=self._session is not None)
            await session.refresh(release_row)
            return self._release_from_row(release_row)


    async def complete_verification(
        self, release_id: uuid.UUID, task_id: str, status: ReleaseStatus
    ) -> bool:
        statement = (
            update(ReleaseModel)
            .where(
                ReleaseModel.id == release_id,
                ReleaseModel.status == ReleaseStatus.EN_VERIFICACION.value,
                # NULL: el worker puede terminar antes de que se anote la tarea al lanzar.
                or_(ReleaseModel.pending_task_id.is_(None), ReleaseModel.pending_task_id == task_id),
            )
            .values(status=status.value)
        )
        async with repository_session(self._session, AsyncSessionLocal) as session:
            result = await session.execute(statement)
            await persist_repository_changes(session, in_transaction=self._session is not None)
            return result.rowcount == 1


    async def update_pending_task(
        self,
        release_id: uuid.UUID,
        task_id: Optional[str],
        previous_status: Optional[ReleaseStatus] = None,
    ) -> None:
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(ReleaseModel).where(ReleaseModel.id == release_id))
            release_row = result.scalar_one_or_none()
            if not release_row:
                raise EntityNotFoundError(_RELEASE_NOT_FOUND)

            setattr(release_row, "pending_task_id", task_id)
            if previous_status is not None:
                setattr(release_row, "previous_status", previous_status.value if hasattr(previous_status, 'value') else previous_status)

            await session.commit()


    async def get_id_by_pending_task(self, task_id: str) -> Optional[uuid.UUID]:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(ReleaseModel.id).where(ReleaseModel.pending_task_id == task_id)
            )
            return result.scalar_one_or_none()


    async def delete(self, release_id: uuid.UUID) -> None:
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(ReleaseModel).where(ReleaseModel.id == release_id))
            release_row = result.scalar_one_or_none()
            if not release_row:
                raise EntityNotFoundError(_RELEASE_NOT_FOUND)

            await session.delete(release_row)
            await session.commit()


    async def get_artifact_by_id(self, artifact_id: uuid.UUID) -> Optional[Artifact]:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(ArtifactModel).where(ArtifactModel.id == artifact_id)
            )
            artifact_row = result.scalar_one_or_none()
            if not artifact_row:
                return None
            return _artifact_from_row(artifact_row)


    async def delete_artifact(self, artifact_id: uuid.UUID) -> None:
        async with AsyncSessionLocal() as session:
            artifact_model = await session.get(ArtifactModel, artifact_id)
            if not artifact_model:
                raise EntityNotFoundError("Artifact no encontrado")
            await session.delete(artifact_model)
            await session.commit()