"""La autorización de cada ruta no cambia: compara sus guardas con el snapshot versionado.

OpenAPI no refleja `require_*`, así que quitar o cambiar un permiso no altera el
contrato. Si el cambio es intencionado, regenerar con
`UPDATE_GUARDS_SNAPSHOT=1 pytest tests/architecture/test_route_guards.py`.
"""
import difflib
import json
import os
from pathlib import Path

from isolated_app import run_isolated

SNAPSHOT = Path(__file__).with_name("guards.snapshot.json")

# `iter_route_contexts` recorre los routers incluidos y aplica sus prefijos y
# dependencias; `app.routes` no los aplana. Las guardas se recogen en preorden,
# incluidas las anidadas, con los argumentos capturados por cada factoría.
_DUMP = """
import enum, inspect, json
from fastapi.routing import iter_route_contexts
from fastapi.security import HTTPBearer
from bootstrap.application import create_app

def stable(value):
    if inspect.isfunction(value):
        return value.__qualname__.split(".")[0]
    return str(value) if isinstance(value, enum.Enum) else repr(value)

def guards(dependant):
    for child in dependant.dependencies:
        call = child.call
        if isinstance(call, HTTPBearer):
            yield f"HTTPBearer(auto_error={call.auto_error})"
        elif getattr(call, "__qualname__", "").startswith(("require_", "get_current_")):
            captured = inspect.getclosurevars(call).nonlocals
            arguments = ", ".join(f"{name}={stable(value)}" for name, value in sorted(captured.items()))
            yield f"{call.__qualname__.split('.')[0]}({arguments})"
        yield from guards(child)

app = create_app()
routes = {}
for route in iter_route_contexts(app.routes):
    dependant = getattr(route, "dependant", None)
    if dependant is None:
        continue
    for method in route.methods:
        key = f"{method} {route.path}"
        assert key not in routes, f"Ruta duplicada: {key}"
        routes[key] = list(guards(dependant))
operations = [f"{m.upper()} {path}" for path, ops in app.openapi()["paths"].items() for m in ops]
print(json.dumps({"routes": routes, "operations": operations}))
"""


def test_route_guards_match_snapshot():
    dump = run_isolated(_DUMP)
    routes = dump["routes"]
    assert len(routes) > 100, f"Solo se han recorrido {len(routes)} rutas"
    missing = sorted(set(dump["operations"]) - set(routes))
    assert not missing, f"Operaciones publicadas sin recorrer: {missing}"

    current = json.dumps(routes, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if os.environ.get("UPDATE_GUARDS_SNAPSHOT"):
        SNAPSHOT.write_text(current, encoding="utf-8", newline="\n")

    expected = SNAPSHOT.read_text(encoding="utf-8")

    diff = "\n".join(difflib.unified_diff(
        expected.splitlines(), current.splitlines(), "snapshot", "actual", lineterm="", n=8,
    ))
    assert current == expected, f"Las guardas de las rutas han cambiado:\n{diff[:4000]}"
