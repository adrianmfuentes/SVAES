"""Errores HTTP como documentos `application/problem+json` (RFC 9457)."""
from collections.abc import Mapping
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from starlette.exceptions import HTTPException

from shared.domain.exceptions import (
    AuthenticationError,
    ConnectorConnectionFailedError,
    DomainException,
    DuplicateEntityError,
    EntityNotFoundError,
    ReleaseInvalidStateError,
)
from shared.infrastructure.api_errors import ERROR_INTERNO, InternalApiError
from shared.infrastructure.logger import get_logger

PROBLEM_MEDIA_TYPE = "application/problem+json"
_log = get_logger(__name__)

# Las subclases de DomainException ganan a la base: Starlette resuelve por MRO.
_DOMAIN_STATUS = {
    EntityNotFoundError: 404,
    ReleaseInvalidStateError: 409,
    DuplicateEntityError: 409,
    AuthenticationError: 401,
    ConnectorConnectionFailedError: 400,
    DomainException: 400,
}


class ProblemResponse(JSONResponse):
    media_type = PROBLEM_MEDIA_TYPE


def problem(status: int, detail: str, headers: Mapping[str, str] | None = None, **extra) -> ProblemResponse:
    body = {"type": "about:blank", "title": HTTPStatus(status).phrase, "status": status, "detail": detail, **extra}
    return ProblemResponse(body, status_code=status, headers=headers)


def register_problem_handlers(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def _http(request: Request, exc: HTTPException):
        return problem(exc.status_code, str(exc.detail), exc.headers)

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):
        errors = [{k: e[k] for k in ("loc", "msg", "type")} for e in exc.errors()]
        detail = "; ".join(f"{'.'.join(map(str, e['loc'][1:] or e['loc']))}: {e['msg']}" for e in errors)
        return problem(422, detail, errors=jsonable_encoder(errors))

    @app.exception_handler(RateLimitExceeded)
    async def _rate_limit(request: Request, exc: RateLimitExceeded):
        retry_after = str(getattr(exc, "retry_after", 60))
        return problem(429, str(getattr(exc, "detail", "Rate limit exceeded")), {"Retry-After": retry_after})

    for exception, status in _DOMAIN_STATUS.items():
        async def _domain(request: Request, exc: Exception, status: int = status):
            return problem(status, str(exc))

        app.add_exception_handler(exception, _domain)

    async def _crash(request: Request, detail: str):
        _log.exception("Unhandled exception on %s %s", request.method, request.url.path)
        return problem(500, detail)

    @app.exception_handler(InternalApiError)
    async def _internal(request: Request, exc: InternalApiError):
        return await _crash(request, ERROR_INTERNO)

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        return await _crash(request, "Internal server error")
