import logging
import os
import sys
from contextlib import asynccontextmanager
from typing import Dict, List, Optional
from uuid import UUID, uuid4
from unittest.mock import patch

import pytest
import pytest_asyncio

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "api", "src"))

from features.identity.application.ports.i_user_repository import IUserRepository
from features.identity.domain.user import User
_log = logging.getLogger(__name__)

# Shared test Redis URL
TEST_REDIS_URL = "redis://localhost:6379/0"


def _read_env_password():
    env_path = os.path.join(os.path.dirname(__file__), "..", "..", ".env")
    try:
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if line.startswith("POSTGRES_PASSWORD="):
                    return line.split("=", 1)[1]
    except FileNotFoundError:
        pass
    return "svaes"


@pytest.fixture(scope="session")
def anyio_backend():
    return "asyncio"


@pytest.fixture(scope="session")
def _test_env():
    postgres_password = os.environ.get("POSTGRES_PASSWORD", _read_env_password())
    os.environ.update({
        "DATABASE_URL": f"postgresql+asyncpg://svaes:{postgres_password}@localhost:5432/svaes_test",
        "ENVIRONMENT": "test",
        "JWT_SECRET_KEY": "security-test-secret-key-not-for-production",
        "JWT_ALGORITHM": "HS256",
        "JWT_EXPIRE_MINUTES": "60",
        "ALLOWED_ORIGINS": "*",
        "ENCRYPTION_KEY": "dMs9Bu4qV9bunZU511boUnNpC0jYXubAfB8a5VPynsE=",
        "REDIS_URL": TEST_REDIS_URL,
        "CELERY_BROKER_URL": TEST_REDIS_URL,
        "CELERY_RESULT_BACKEND": TEST_REDIS_URL,
        "ENGINE_URL": "http://localhost:8081",
        "ENGINE_API_KEY": "test-engine-api-key",
        "ADMIN_EMAIL": "admin@test.local",
        "ADMIN_PASSWORD": "AdminPass1",
    })
    import shared.infrastructure.config as _cfg
    _cfg.get_settings.cache_clear()
    _cfg.settings = _cfg.get_settings()
    yield


@pytest_asyncio.fixture(scope="session")
async def _test_db(_test_env):
    from sqlalchemy.ext.asyncio import create_async_engine
    from shared.infrastructure.database.models import Base

    engine = create_async_engine(os.environ["DATABASE_URL"], echo=False)

    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        _db_available = True
    except Exception:
        _log.exception("Schema creation (Base.metadata.create_all) failed")
        _db_available = False

    yield _db_available

    if _db_available:
        try:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.drop_all)
        except Exception:
            _log.exception("Schema teardown (Base.metadata.drop_all) failed")
        try:
            await engine.dispose()
        except Exception:
            _log.exception("Test engine dispose failed")


class InMemoryUserRepository(IUserRepository):
    """In-memory user repository used when PostgreSQL is unavailable."""

    def __init__(self) -> None:
        self._by_email: Dict[str, User] = {}
        self._by_id: Dict[UUID, User] = {}
        self._by_activation: Dict[str, User] = {}

    async def create(self, user: User) -> User:
        self._by_email[user.email] = user
        self._by_id[user.id] = user
        if user.activation_token:
            self._by_activation[user.activation_token] = user
        return user

    async def get_by_id(self, user_id: UUID) -> Optional[User]:
        return self._by_id.get(user_id)

    async def get_by_email(self, email: str) -> Optional[User]:
        return self._by_email.get(email)

    async def list_all(
        self,
        organization_id: Optional[UUID] = None,
        active_only: bool = True,
        skip: int = 0,
        limit: int = 100,
    ) -> List[User]:
        users = list(self._by_email.values())
        if active_only:
            users = [u for u in users if u.is_active]
        return users[skip : skip + limit]

    async def update(self, user: User) -> User:
        self._by_email[user.email] = user
        self._by_id[user.id] = user
        return user

    async def get_by_activation_token(self, token: str) -> Optional[User]:
        return self._by_activation.get(token)

    async def delete(self, user_id: UUID) -> None:
        user = self._by_id.pop(user_id, None)
        if user and user.email in self._by_email:
            del self._by_email[user.email]


@pytest_asyncio.fixture
async def client(_test_db):
    from main import app
    from httpx import AsyncClient, ASGITransport

    @asynccontextmanager
    async def _test_lifespan(app):
        yield

    app.router.lifespan_context = _test_lifespan

    if _test_db:
        from shared.infrastructure.database.models import Base
        from shared.infrastructure.database.get_async_session import engine

        try:
            async with engine.begin() as conn:
                for table in reversed(Base.metadata.sorted_tables):
                    await conn.execute(table.delete())
        except Exception:
            pass

    db_overrides = []
    db_patches = []
    if not _test_db:
        from features.identity.infrastructure.api.providers import get_user_repository

        mock_repo = InMemoryUserRepository()
        app.dependency_overrides[get_user_repository] = lambda: mock_repo
        db_overrides.append(get_user_repository)
        # Los casos de uso los compone bootstrap: el repositorio se sustituye allí.
        for module in ("bootstrap.containers.identity", "bootstrap.containers.organizations"):
            db_patch = patch(f"{module}.get_user_repository", return_value=mock_repo)
            db_patch.start()
            db_patches.append(db_patch)

    async with AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=True),
        base_url="http://test", # NOSONAR
    ) as ac:
        yield ac

    if _test_db:
        from shared.infrastructure.database.get_async_session import engine
        try:
            await engine.dispose()
        except Exception:
            pass

    for dep in db_overrides:
        app.dependency_overrides.pop(dep, None)
    for db_patch in db_patches:
        db_patch.stop()


@pytest.fixture
def test_user_id():
    return uuid4()


@pytest.fixture
def auth_token():
    from shared.domain.enums import UserRole
    from features.identity.infrastructure.gateways.jwt_handler import JwtHandler

    handler = JwtHandler(
        secret=os.environ["JWT_SECRET_KEY"],
        algorithm=os.environ["JWT_ALGORITHM"],
        access_token_expire_minutes=60,
        refresh_token_expire_days=30,
        redis_url=os.environ["REDIS_URL"],
    )
    token = handler.create_access_token(
        user_id=uuid4(),
        email="test@example.com",
        role=UserRole.U3,
        organization_id=uuid4(),
    )
    return token


@pytest.fixture
def auth_headers(auth_token):
    return {"Authorization": f"Bearer {auth_token}"}


@pytest.fixture
def unauth_headers():
    return {"Authorization": "Bearer invalid-token"}


@pytest.fixture
def basic_user_token():
    from shared.domain.enums import UserRole
    from features.identity.infrastructure.gateways.jwt_handler import JwtHandler

    handler = JwtHandler(
        secret=os.environ["JWT_SECRET_KEY"],
        algorithm=os.environ["JWT_ALGORITHM"],
        access_token_expire_minutes=60,
        refresh_token_expire_days=30,
        redis_url=os.environ["REDIS_URL"],
    )
    token = handler.create_access_token(
        user_id=uuid4(),
        email="basic@example.com",
        role=UserRole.U2,
        organization_id=uuid4(),
    )
    return token


@pytest.fixture
def malicious_payloads():
    return [
        "' OR '1'='1",
        "<script>alert('xss')</script>",
        "'; DROP TABLE users; --",
        "${7*7}",
        "../etc/passwd",
        "__proto__",
        "constructor",
        "{{7*7}}",
    ]
