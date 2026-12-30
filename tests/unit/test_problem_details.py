"""Todos los errores salen como application/problem+json (RFC 9457)."""
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from bootstrap.application import create_app
from shared.domain.exceptions import DuplicateEntityError


def _client():
    app = create_app()

    @app.get("/boom/http")
    async def http_error():
        raise HTTPException(403, "No tienes permiso", headers={"X-Extra": "1"})

    @app.get("/boom/domain")
    async def domain_error():
        raise DuplicateEntityError("Ya existe")

    @app.get("/boom/crash")
    async def crash():
        raise RuntimeError("secreto")

    return TestClient(app, raise_server_exceptions=False)


@pytest.mark.parametrize("path,status,title,detail", [
    ("/boom/http", 403, "Forbidden", "No tienes permiso"),
    ("/boom/domain", 409, "Conflict", "Ya existe"),
    ("/boom/crash", 500, "Internal Server Error", "Internal server error"),
    ("/no-existe", 404, "Not Found", "Not Found"),
])
def test_error_is_a_problem_document(path, status, title, detail):
    response = _client().get(path)
    assert response.status_code == status
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json() == {"type": "about:blank", "title": title, "status": status, "detail": detail}


def test_http_headers_are_preserved():
    assert _client().get("/boom/http").headers["x-extra"] == "1"


def test_validation_errors_keep_detail_as_text_and_list_the_fields():
    body = _client().post("/api/v1/auth/login", json={}).json()
    assert body["status"] == 422
    assert isinstance(body["detail"], str) and "email" in body["detail"]
    assert body["errors"][0]["loc"] == ["body", "email"]
