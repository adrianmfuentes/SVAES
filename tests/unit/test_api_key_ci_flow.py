"""Las API keys sirven para el flujo de CI y no salen de su organización."""
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from bootstrap.application import create_app
from features.projects_releases.infrastructure.api.providers import provide_list_organization_releases
from shared.domain.enums import UserRole
from shared.infrastructure.http.providers import (
    get_api_key_validator, get_authentication_users, get_membership_reader, get_organization_reader,
)

KEY = {"X-API-Key": "svaes_test"}
CI = [
    ("get", "/projects"), ("get", "/projects/{project_id}"), ("get", "/organizations/{org_id}/projects"),
    ("get", "/projects/{project_id}/releases"), ("post", "/projects/{project_id}/releases"),
    ("get", "/releases"), ("get", "/releases/{id}"), ("patch", "/releases/{id}"),
    ("get", "/releases/{id}/artifacts"), ("post", "/releases/{id}/artifacts"),
    ("delete", "/releases/{id}/artifacts/{artifact_id}"), ("post", "/releases/{id}/artifacts/import"),
    ("post", "/releases/{id}/verify"), ("post", "/releases/{id}/cancel"), ("get", "/releases/{id}/results"),
    ("get", "/releases/{id}/results/{rid}"), ("get", "/releases/{id}/verifications/{verification_id}"),
    ("get", "/releases/{id}/results/{rid}/export"), ("get", "/projects/{project_id}/results/export"),
    ("get", "/tasks/{task_id}"), ("get", "/me"), ("get", "/organizations"),
]


def _client():
    user = SimpleNamespace(id=uuid4(), is_active=True, role=UserRole.U2, organization_id=uuid4(), email="ci@test.com")
    keys, users, orgs, releases = AsyncMock(), AsyncMock(), AsyncMock(), AsyncMock()
    keys.validate_api_key.return_value = SimpleNamespace(user_id=user.id, organization_id=user.organization_id)
    users.get_by_id.return_value = user
    # La persona es propietaria de cualquier otra organización consultada.
    orgs.get_by_id.return_value = SimpleNamespace(owner_id=user.id)
    releases.execute.return_value = []
    app = create_app()
    app.dependency_overrides.update({
        get_api_key_validator: lambda: keys,
        get_authentication_users: lambda: users,
        get_organization_reader: lambda: orgs,
        get_membership_reader: lambda: AsyncMock(),
        provide_list_organization_releases: lambda: releases,
    })
    return TestClient(app, raise_server_exceptions=False)


def test_ci_route_accepts_an_api_key():
    assert _client().get("/api/v1/releases", headers=KEY).status_code == 200


def test_administration_route_rejects_an_api_key():
    assert _client().get(f"/api/v1/organizations/{uuid4()}/roles", headers=KEY).status_code == 401


def test_key_cannot_reach_another_organization_of_its_owner():
    assert _client().get(f"/api/v1/organizations/{uuid4()}/projects", headers=KEY).status_code == 403


@pytest.mark.parametrize("method,path", CI)
def test_openapi_declares_the_api_key_scheme(method, path):
    schema = create_app().openapi()
    assert schema["components"]["securitySchemes"]["ApiKeyAuth"]["name"] == "X-API-Key"
    assert {"ApiKeyAuth": []} in schema["paths"]["/api/v1" + path][method]["security"]


def test_openapi_does_not_offer_api_keys_elsewhere():
    paths = create_app().openapi()["paths"]
    offered = {
        (method, path.removeprefix("/api/v1"))
        for path, operations in paths.items()
        for method, operation in operations.items()
        if {"ApiKeyAuth": []} in operation.get("security", [])
    }
    assert offered - set(CI) <= {("post", "/organizations"), ("get", "/organizations/{org_id}")}


def test_routes_shared_with_the_web_also_declare_the_jwt():
    security = create_app().openapi()["paths"]["/api/v1/organizations"]["get"]["security"]
    assert {"HTTPBearer": []} in security and {"ApiKeyAuth": []} in security
