"""Ejecuta código de la API en un proceso aparte, con configuración fija.

Así no se conecta con nada ni depende de (o contamina) el entorno de otros tests:
lo que registren o construyan los demás tests no puede falsear el resultado.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[2] / "api" / "src"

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


def run_isolated(code: str):
    """Ejecuta `code` desde `api/src` y devuelve el JSON de su última línea de salida."""
    process = subprocess.run(
        [sys.executable, "-c", code],
        cwd=SOURCE,
        env={**os.environ, **_ENVIRONMENT},
        capture_output=True,
        encoding="utf-8",
    )
    assert process.returncode == 0, process.stderr
    return json.loads(process.stdout.strip().splitlines()[-1])
