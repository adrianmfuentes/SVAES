import asyncio
import time
from contextlib import asynccontextmanager
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, RedirectResponse
from starlette.middleware.base import BaseHTTPMiddleware
from shared.infrastructure.rate_limit import limiter, api_key_limiter
from shared.infrastructure.http.problems import register_problem_handlers
from shared.infrastructure.http.schemas import ResponseModel
from bootstrap.routers import (
    auth_router,
    organizations_router,
    projects_router,
    releases_router,
    execution_router,
    results_router,
    exports_router,
    connectors_router,
    profiles_router,
    tasks_router,
    users_router,
    custom_roles_router,
    dashboard_router,
    api_keys_router,
    templates_router,
    notifications_router,
    rules_router,
    audit_router,
    access_requests_router,
    feedback_router,
    webhooks_router,
)
from shared.infrastructure.config import Settings, get_settings
from shared.infrastructure.logger import _configure_root_logger, get_logger
from bootstrap.containers.identity import close_jwt_handler, get_jwt_handler
from bootstrap.seed import seed_admin_user, seed_system_profile
from bootstrap.seed_demo import seed_demo_data
from bootstrap.wiring import register_providers


API_V1_PREFIX = "/api/v1"


class HealthResponse(ResponseModel):
    status: str
    service: str
    version: str
_log = get_logger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    settings: Settings = app.state.settings
    _configure_root_logger()
    _log.info("Applying database migrations...")
    alembic_cfg = Config(str(Path(__file__).resolve().parents[2] / "alembic.ini"))
    await asyncio.to_thread(command.upgrade, alembic_cfg, "head")
    _log.info("Database migrations applied")
    await seed_admin_user(settings)
    await seed_system_profile()
    await seed_demo_data(settings)
    from sqlalchemy import text
    from shared.infrastructure.database.get_async_session import AsyncSessionLocal, engine

    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
        get_jwt_handler(settings)
        _log.info("SVAES API starting up (env=%s)", settings.environment)
        yield
    finally:
        _log.info("SVAES API shutting down")
        close_jwt_handler(settings)
        await engine.dispose()


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(
        title="SVAES API",
        description="Automatic Software Delivery Verification System",
        version="1.0.0",
        lifespan=lifespan,
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None if settings.is_production else "/redoc",
    )

    app.state.settings = settings
    app.state.limiter = limiter
    app.state.api_key_limiter = api_key_limiter
    register_providers(app)


    register_problem_handlers(app)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["Link"],
        max_age=600,
    )

    if settings.is_production:
        @app.middleware("http")
        async def https_redirect(request: Request, call_next):
            # Respect X-Forwarded-Proto set by the TLS-terminating reverse proxy.
            # Only redirect when the original client request arrived over plain HTTP.
            proto = request.headers.get("X-Forwarded-Proto", "https")
            if proto == "http":
                url = request.url.replace(scheme="https")
                return RedirectResponse(url=str(url), status_code=307)
            return await call_next(request)


    # ---------------------------------------------------------------------------
    # Request logging middleware
    # ---------------------------------------------------------------------------
    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        if settings.is_production:
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "DENY"
            response.headers["X-XSS-Protection"] = "1; mode=block"
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
            response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response


    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        start = time.perf_counter()
        import uuid
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        duration_ms = (time.perf_counter() - start) * 1000
        _log.info(
            "request_id=%s %s %s → %d (%.1fms)",
            request_id,
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
        )
        return response


    # ---------------------------------------------------------------------------
    # Routers
    # ---------------------------------------------------------------------------
    app.include_router(auth_router)
    app.include_router(organizations_router)
    app.include_router(projects_router)
    app.include_router(releases_router)
    app.include_router(execution_router)
    app.include_router(results_router)
    app.include_router(exports_router)
    app.include_router(connectors_router)
    app.include_router(profiles_router)
    app.include_router(tasks_router)
    app.include_router(users_router)
    app.include_router(custom_roles_router)
    app.include_router(dashboard_router)
    app.include_router(api_keys_router)
    app.include_router(templates_router)
    app.include_router(notifications_router)
    app.include_router(rules_router)
    app.include_router(audit_router)
    app.include_router(access_requests_router)
    app.include_router(feedback_router)
    app.include_router(webhooks_router)


    # ---------------------------------------------------------------------------
    # Health check
    # ---------------------------------------------------------------------------
    @app.get("/health", tags=["System"], response_model=HealthResponse)
    async def health():
        return {"status": "ok", "service": "svaes-api", "version": "1.0.0"}

    return app
