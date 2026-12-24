"""`bootstrap` es el único composition root: nadie depende de él salvo `main`."""
from pathlib import Path

from graph import build_graph

SOURCE = Path(__file__).resolve().parents[2] / "api" / "src"


def _violations(sources: tuple[str, ...], forbidden: str) -> list[str]:
    graph = build_graph(SOURCE)
    assert any(module.startswith(f"{forbidden}.") for module in graph), f"No existe el paquete {forbidden}"
    return sorted(
        f"{module} -> {target}"
        for module, targets in graph.items()
        if module.split(".")[0] in sources
        for target in targets
        if target.split(".")[0] == forbidden
    )


def test_features_and_shared_do_not_import_bootstrap():
    violations = _violations(("features", "shared"), "bootstrap")

    assert not violations, "\n".join(violations)


def test_shared_does_not_import_features():
    violations = _violations(("shared",), "features")

    assert not violations, "\n".join(violations)


def test_only_main_and_bootstrap_import_bootstrap():
    graph = build_graph(SOURCE)

    importers = {
        module.split(".")[0]
        for module, targets in graph.items()
        if any(target.startswith("bootstrap.") for target in targets)
    }

    assert importers <= {"main", "bootstrap"}, f"Importan bootstrap: {sorted(importers)}"


def test_celery_entry_point_registers_both_tasks():
    """Los nombres de tarea son el contrato con las colas y con el beat: no pueden cambiar."""
    graph = build_graph(SOURCE)

    assert {"bootstrap.workers.verification_worker", "bootstrap.workers.scheduler_worker"} <= graph["bootstrap.worker"]
