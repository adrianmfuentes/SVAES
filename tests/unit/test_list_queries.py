"""Las listas paginan en la base de datos, y los duplicados de nombre son un conflicto."""
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker
# El conftest sustituye `sqlalchemy.ext.asyncio.create_async_engine`; aquí hace falta el real.
from sqlalchemy.ext.asyncio.engine import create_async_engine

from features.projects_releases.domain.project import Project
from features.projects_releases.infrastructure.persistence import project_repository as projects_module
from shared.domain.exceptions import DuplicateEntityError
from shared.infrastructure.api_errors import handle_internal_errors
from shared.infrastructure.database.models.organization_model import OrganizationModel
from shared.infrastructure.database.models.project_model import ProjectModel


@pytest.fixture
async def repository(monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        for model in (OrganizationModel, ProjectModel):
            await connection.run_sync(model.__table__.create)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(projects_module, "AsyncSessionLocal", sessions)
    yield projects_module.SqlProjectRepository(), sessions
    await engine.dispose()


async def _organization(sessions, active: bool):
    organization_id = uuid4()
    async with sessions() as session:
        session.add(OrganizationModel(
            id=organization_id, name=str(organization_id), slug=str(organization_id),
            owner_id=uuid4(), is_active=active, created_at=datetime.now(timezone.utc),
        ))
        await session.commit()
    return organization_id


def _project(organization_id, name: str) -> Project:
    return Project(organization_id=organization_id, name=name, description="", profile_id=None)


async def test_duplicate_project_name_is_a_conflict(repository):
    projects, sessions = repository
    organization_id = await _organization(sessions, True)
    await projects.create(_project(organization_id, "a"))
    other = await projects.create(_project(organization_id, "b"))

    with pytest.raises(DuplicateEntityError):
        await projects.create(_project(organization_id, "a"))
    other.name = "a"
    with pytest.raises(DuplicateEntityError):
        await projects.update(other)


async def test_global_listing_skips_inactive_organizations_and_pages_in_the_query(repository):
    projects, sessions = repository
    active = await _organization(sessions, True)
    inactive = await _organization(sessions, False)
    for name in "abc":
        await projects.create(_project(active, name))
    await projects.create(_project(inactive, "z"))

    page = await projects.list_in_active_organizations(skip=1, limit=5)

    assert [p.name for p in page] == ["b", "c"]


async def test_internal_error_wrapper_lets_duplicates_through():
    @handle_internal_errors
    async def endpoint():
        raise DuplicateEntityError("repetido")

    with pytest.raises(DuplicateEntityError):
        await endpoint()
