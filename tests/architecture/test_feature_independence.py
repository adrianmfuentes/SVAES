"""Las features no se conocen entre sí: colaboran por puertos propios que `bootstrap` adapta."""
from pathlib import Path

from graph import build_graph, collapse, cross_feature_imports, find_cycle

SOURCE = Path(__file__).resolve().parents[2] / "api" / "src"


def test_detector_reports_synthetic_violation_and_package_cycle(tmp_path):
    files = {
        "features/__init__.py": "",
        "features/a/__init__.py": "",
        "features/a/uno.py": "def lazy():\n    from ..b import dos\n",
        "features/a/tres.py": "",
        "features/b/__init__.py": "",
        "features/b/dos.py": "",
        "features/b/cuatro.py": "from features.a import tres\n",
    }
    for name, code in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(code, encoding="utf-8")

    graph = build_graph(tmp_path)

    assert cross_feature_imports(graph) == [
        "features.a.uno -> features.b.dos",
        "features.b.cuatro -> features.a.tres",
    ]
    # No hay ciclo entre módulos, pero sí entre los paquetes de las dos features.
    assert find_cycle(graph) is None
    assert find_cycle(collapse(graph, 2)) == ["features.a", "features.b", "features.a"]


def test_detector_reports_import_of_a_package_without_init(tmp_path):
    """El código usa paquetes de espacio de nombres: importar uno también es una dependencia."""
    files = {
        "features/a/uno.py": "from features.b import domain\n",
        "features/b/domain/dos.py": "",
    }
    for name, code in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(code, encoding="utf-8")

    assert cross_feature_imports(build_graph(tmp_path)) == ["features.a.uno -> features.b.domain"]


def test_no_feature_imports_another_feature():
    graph = build_graph(SOURCE)
    assert any(module.startswith("features.") for module in graph), "No existe el paquete features"

    violations = cross_feature_imports(graph)

    assert not violations, "\n".join(violations)


def test_packages_have_no_cycles():
    graph = build_graph(SOURCE)

    # 1: capas raíz; 2: features y paquetes de shared/bootstrap; 3: capas de cada feature.
    for depth in (1, 2, 3):
        cycle = find_cycle(collapse(graph, depth))
        assert cycle is None, f"Ciclo entre paquetes (nivel {depth}): " + " -> ".join(cycle or [])
