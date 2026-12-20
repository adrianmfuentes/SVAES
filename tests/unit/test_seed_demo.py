import logging
from types import SimpleNamespace

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker
from sqlalchemy.ext.asyncio.engine import create_async_engine

from bootstrap import seed_demo
from features.verification.infrastructure.persistence.result_model import VerificationResultModel
from shared.infrastructure.database.models import Base
from shared.infrastructure.database.models.artifact_model import ArtifactModel
from shared.infrastructure.database.models.organization_model import OrganizationModel
from shared.infrastructure.database.models.profile_model import VerificationProfileModel
from shared.infrastructure.database.models.project_model import ProjectModel
from shared.infrastructure.database.models.release_model import ReleaseModel
from shared.infrastructure.database.models.user_membership_model import UserMembershipModel
from shared.infrastructure.database.models.user_model import UserModel

_MODELS = [
    OrganizationModel,
    UserModel,
    UserMembershipModel,
    ProjectModel,
    VerificationProfileModel,
    ReleaseModel,
    ArtifactModel,
    VerificationResultModel,
]


@pytest.fixture
async def sessions(monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all, tables=[m.__table__ for m in _MODELS])
    factory = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(seed_demo, "AsyncSessionLocal", factory)
    yield factory
    await engine.dispose()


async def _organizations(factory) -> int:
    async with factory() as session:
        return await session.scalar(select(func.count()).select_from(OrganizationModel))


async def test_seeds_once_and_never_logs_the_password(sessions, caplog):
    settings = SimpleNamespace(environment="development")

    with caplog.at_level(logging.INFO):
        await seed_demo.seed_demo_data(settings)
        await seed_demo.seed_demo_data(settings)

    assert await _organizations(sessions) == 1
    assert seed_demo.DEMO_PASSWORD not in caplog.text


async def test_does_nothing_outside_development(sessions):
    await seed_demo.seed_demo_data(SimpleNamespace(environment="production"))

    assert await _organizations(sessions) == 0
