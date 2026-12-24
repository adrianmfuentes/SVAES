"""Sin ciclos entre módulos, y pruebas del propio detector sobre proyectos sintéticos."""
from pathlib import Path

from graph import build_graph, find_cycle

SOURCE = Path(__file__).resolve().parents[2] / "api" / "src"


def _project(root: Path, files: dict[str, str]) -> Path:
    for name, code in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(code, encoding="utf-8")
    return root


def test_detector_reports_absolute_cycle(tmp_path):
    project = _project(tmp_path, {
        "pkg/__init__.py": "",
        "pkg/a.py": "import pkg.b\n",
        "pkg/b.py": "from pkg.a import thing\n",
    })

    assert find_cycle(build_graph(project)) == ["pkg.a", "pkg.b", "pkg.a"]


def test_detector_reports_relative_cycle_inside_functions(tmp_path):
    project = _project(tmp_path, {
        "pkg/__init__.py": "",
        "pkg/a.py": "from .sub import b\n",
        "pkg/sub/__init__.py": "",
        "pkg/sub/b.py": "def lazy():\n    from .. import a\n",
    })

    assert find_cycle(build_graph(project)) == ["pkg.a", "pkg.sub.b", "pkg.a"]


def test_detector_reports_cycle_through_package_init(tmp_path):
    project = _project(tmp_path, {
        "pkg/__init__.py": "from .a import thing\nNAME = 1\n",
        "pkg/a.py": "from . import NAME\n",
    })

    assert find_cycle(build_graph(project)) == ["pkg", "pkg.a", "pkg"]


def test_detector_accepts_acyclic_project(tmp_path):
    project = _project(tmp_path, {
        "pkg/__init__.py": "from .a import thing\n",
        "pkg/a.py": "import os\nfrom pkg.b import other\n",
        "pkg/b.py": "",
    })

    assert find_cycle(build_graph(project)) is None


def test_modules_have_no_cycles():
    graph = build_graph(SOURCE)
    assert graph, f"No se encontraron módulos en {SOURCE}"

    cycle = find_cycle(graph)

    assert cycle is None, "Ciclo de imports: " + " -> ".join(cycle or [])
