"""Screaming Architecture: la capa de aplicación se organiza por capacidad e intención, no en servicios."""
import ast
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[2] / "api" / "src"


def _violations(source: Path) -> list[str]:
    """Módulos `*_service`, clases `*Service` y carpetas genéricas `use_cases` dentro de `application`."""
    found = []
    for layer in [*source.glob("features/*/application"), source / "shared" / "application"]:
        for path in sorted(layer.rglob("*.py")):
            relative = path.relative_to(source).as_posix()
            if path.stem.endswith("_service"):
                found.append(f"módulo de servicio: {relative}")
            if "use_cases" in path.relative_to(source).parts:
                found.append(f"carpeta genérica: {relative}")
            found.extend(
                f"clase de servicio: {relative}:{node.name}"
                for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
                if isinstance(node, ast.ClassDef) and node.name.endswith("Service")
            )
    return found


def test_detector_finds_services_in_application(tmp_path):
    application = tmp_path / "features" / "demo" / "application" / "use_cases"
    application.mkdir(parents=True)
    (application / "demo_service.py").write_text("class IDemoService:\n    pass\n", encoding="utf-8")

    found = _violations(tmp_path)

    assert len(found) == 3, found


def test_detector_accepts_one_use_case_per_intention(tmp_path):
    application = tmp_path / "features" / "demo" / "application" / "orders"
    application.mkdir(parents=True)
    (application / "cancel_order.py").write_text("class CancelOrder:\n    pass\n", encoding="utf-8")

    assert _violations(tmp_path) == []


def test_application_layer_has_no_services():
    violations = _violations(SOURCE)

    assert not violations, "\n".join(violations)
