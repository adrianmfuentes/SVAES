"""El contrato HTTP no cambia: compara `app.openapi()` con el snapshot versionado.

Si el cambio de contrato es intencionado, regenerar con
`UPDATE_OPENAPI_SNAPSHOT=1 pytest tests/architecture/test_openapi_contract.py`.
"""
import difflib
import json
import os
import subprocess
import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[2] / "api" / "src"
SNAPSHOT = Path(__file__).with_name("openapi.snapshot.json")

# La aplicación se construye en un proceso aparte, con configuración fija y sin
# conectar con nada, para no depender de (ni contaminar) el entorno de otros tests.
_ENVIRONMENT = {
    "ENVIRONMENT": "test",
    "DATABASE_URL": "postgresql+asyncpg://openapi:openapi@localhost/openapi",
    "JWT_SECRET_KEY": "openapi-snapshot-secret-key-not-used-at-all",
    "JWT_ALGORITHM": "HS256",
    "JWT_EXPIRE_MINUTES": "30",
    "ALLOWED_ORIGINS": "http://localhost",
    "REDIS_URL": "redis://localhost:6379/0",
    "CELERY_BROKER_URL": "redis://localhost:6379/0",
    "CELERY_RESULT_BACKEND": "redis://localhost:6379/0",
    "ENGINE_URL": "http://localhost:8081",
    "ENGINE_API_KEY": "openapi-snapshot",
    "ADMIN_EMAIL": "admin@test.local",
    "ADMIN_PASSWORD": "openapi-snapshot-password",
    "ENCRYPTION_KEY": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
    "API_KEY_PEPPER": "openapi-snapshot-pepper",
    "PYTHONIOENCODING": "utf-8",
}
_DUMP = "import json; from bootstrap.application import create_app; print(json.dumps(create_app().openapi()))"


def _current_contract() -> str:
    process = subprocess.run(
        [sys.executable, "-c", _DUMP],
        cwd=SOURCE,
        env={**os.environ, **_ENVIRONMENT},
        capture_output=True,
        encoding="utf-8",
    )
    assert process.returncode == 0, process.stderr
    schema = json.loads(process.stdout.strip().splitlines()[-1])
    # El orden de los parámetros depende del orden de las dependencias, no del contrato.
    for operations in schema["paths"].values():
        for operation in operations.values():
            operation.get("parameters", []).sort(key=lambda p: (p["in"], p["name"]))
    return json.dumps(schema, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def test_openapi_contract_matches_snapshot():
    current = _current_contract()
    if os.environ.get("UPDATE_OPENAPI_SNAPSHOT"):
        SNAPSHOT.write_text(current, encoding="utf-8", newline="\n")

    expected = SNAPSHOT.read_text(encoding="utf-8")

    diff = "\n".join(difflib.unified_diff(
        expected.splitlines(), current.splitlines(), "snapshot", "actual", lineterm="", n=3,
    ))
    assert current == expected, f"El contrato HTTP ha cambiado:\n{diff[:4000]}"
