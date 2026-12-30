"""Toda respuesta con cuerpo declara su esquema en OpenAPI."""
from bootstrap.application import create_app


def _is_opaque(schema: dict) -> bool:
    if "anyOf" in schema:
        return any(_is_opaque(option) for option in schema["anyOf"])
    if schema.get("type") == "array":
        return _is_opaque(schema.get("items", {}))
    return "$ref" not in schema


def test_every_json_response_declares_a_schema():
    opaque = []
    for path, operations in create_app().openapi()["paths"].items():
        for method, operation in operations.items():
            for status, response in operation["responses"].items():
                if not status.startswith("2") or status == "204":
                    continue
                content = response.get("content", {})
                if not content:
                    opaque.append(f"{method} {path}")
                elif "application/json" in content and _is_opaque(content["application/json"]["schema"]):
                    opaque.append(f"{method} {path}")
    # `browse` devuelve los elementos tal cual los entrega cada herramienta externa.
    assert opaque == ["get /api/v1/organizations/{org_id}/connectors/{connector_id}/browse"]


def test_file_downloads_declare_their_media_type():
    paths = create_app().openapi()["paths"]
    pdf = paths["/api/v1/releases/{id}/results/{rid}/export"]["get"]["responses"]["200"]["content"]
    csv = paths["/api/v1/projects/{project_id}/results/export"]["get"]["responses"]["200"]["content"]
    assert list(pdf) == ["application/pdf"] and list(csv) == ["text/csv"]
