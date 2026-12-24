"""Lista blanca de las capas internas: el dominio y la aplicación solo ven lo que las reglas 1 y 2 permiten.

`import-linter` (api/pyproject.toml) solo puede bloquear librerías enumeradas; aquí falla cualquiera
que no sea de la biblioteca estándar.
"""
import ast
import sys
from pathlib import Path

from graph import build_graph

SOURCE = Path(__file__).resolve().parents[2] / "api" / "src"
INTERNAL = {"bootstrap", "features", "shared"}


def _layer(module: str) -> tuple[str, str] | None:
    """(propietario, capa) de un módulo interno: `features.x` o `shared`, y su capa."""
    parts = module.split(".")
    depth = 2 if parts[0] == "features" else 1
    if parts[0] not in ("features", "shared") or len(parts) <= depth:
        return None
    return ".".join(parts[:depth]), parts[depth]


def _allowed(source: tuple[str, str], target: tuple[str, str] | None) -> bool:
    owner, layer = source
    inner = {"domain"} if layer == "domain" else {"domain", "application"}
    return target is not None and target[0] in (owner, "shared") and target[1] in inner


def _external(path: Path):
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8-sig"))):
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and not node.level:
            modules = [node.module or ""]
        else:
            continue
        for module in modules:
            top = module.split(".")[0]
            if top not in INTERNAL and top not in sys.stdlib_module_names:
                yield module


def _violations(root: Path) -> list[str]:
    graph = build_graph(root)
    found = []
    for module, targets in graph.items():
        source = _layer(module)
        if source is None or source[1] not in ("domain", "application"):
            continue
        base = root.joinpath(*module.split("."))
        path = base / "__init__.py" if (base / "__init__.py").exists() else base.with_suffix(".py")
        found.extend(f"{module} -> {target}" for target in targets if not _allowed(source, _layer(target)))
        if path.exists():  # los paquetes sin `__init__.py` no tienen código propio
            found.extend(f"{module} -> {external}" for external in _external(path))
    return sorted(found)


def test_detector_reports_every_forbidden_dependency(tmp_path):
    files = {
        "features/a/domain/entity.py": "import os\nimport sqlalchemy\nfrom ..application import case\n",
        "features/a/application/case.py": "def lazy():\n    from ..infrastructure import repo\n",
        "features/a/infrastructure/repo.py": "import sqlalchemy\n",
        "shared/domain/enums.py": "import enum\n",
    }
    for name, code in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(code, encoding="utf-8")

    assert _violations(tmp_path) == [
        "features.a.application.case -> features.a.infrastructure.repo",
        "features.a.domain.entity -> features.a.application.case",
        "features.a.domain.entity -> sqlalchemy",
    ]


def test_inner_layers_only_depend_inwards():
    graph = build_graph(SOURCE)
    assert any(_layer(module) and _layer(module)[1] == "domain" for module in graph), "No hay dominio"

    violations = _violations(SOURCE)

    assert not violations, "\n".join(violations)
