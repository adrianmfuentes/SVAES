"""Todas las listas se paginan igual: skip/limit acotados y cabecera Link (RFC 8288)."""
from typing import Annotated

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from bootstrap.application import create_app
from shared.infrastructure.http.pagination import Pagination

LISTS = [
    "/organizations", "/projects", "/organizations/{org_id}/projects", "/projects/{project_id}/releases",
    "/releases", "/releases/{id}/artifacts", "/releases/{id}/results", "/organizations/{org_id}/connectors",
    "/organizations/{org_id}/profiles", "/organizations/{org_id}/users", "/organizations/{org_id}/roles",
    "/admin/users", "/users/me/organizations", "/users/{user_id}/api-keys", "/templates",
    "/notifications/channels", "/access-requests", "/feedback/public", "/audit/logs",
]


def _client():
    app = FastAPI()

    @app.get("/n")
    async def numbers(page: Annotated[Pagination, Depends()]):
        return page.slice(list(range(5)))

    return TestClient(app)


def test_middle_page_links_to_previous_and_next():
    response = _client().get("/n?skip=2&limit=2")
    assert response.json() == [2, 3]
    assert response.headers["link"] == '</n?skip=0&limit=2>; rel="prev", </n?skip=4&limit=2>; rel="next"'


def test_single_page_has_no_links():
    response = _client().get("/n")
    assert response.json() == [0, 1, 2, 3, 4]
    assert "link" not in response.headers


@pytest.mark.parametrize("query", ["limit=0", "limit=501", "skip=-1"])
def test_out_of_range_values_are_rejected(query):
    assert _client().get(f"/n?{query}").status_code == 422


@pytest.mark.parametrize("path", LISTS)
def test_list_endpoint_is_paginated(path):
    operation = create_app().openapi()["paths"]["/api/v1" + path]["get"]
    params = {p["name"]: p["schema"] for p in operation["parameters"] if p["in"] == "query"}
    assert params["limit"]["maximum"] == 500
    assert params["skip"]["minimum"] == 0
