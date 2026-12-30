"""Cada recurso tiene una única URI."""
from bootstrap.application import create_app


def test_a_project_is_only_exposed_at_its_canonical_uri():
    paths = create_app().openapi()["paths"]
    assert "get" in paths["/api/v1/projects/{project_id}"]
    assert "/api/v1/organizations/{org_id}/projects/{project_id}" not in paths
