"""El contrato HTTP no cambia: compara `app.openapi()` con el snapshot versionado.

Si el cambio de contrato es intencionado, regenerar con
`UPDATE_OPENAPI_SNAPSHOT=1 pytest tests/architecture/test_openapi_contract.py`.
"""
import difflib
import json
import os
from pathlib import Path

from isolated_app import run_isolated

SNAPSHOT = Path(__file__).with_name("openapi.snapshot.json")

_DUMP = "import json; from bootstrap.application import create_app; print(json.dumps(create_app().openapi()))"


def _current_contract() -> str:
    schema = run_isolated(_DUMP)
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
