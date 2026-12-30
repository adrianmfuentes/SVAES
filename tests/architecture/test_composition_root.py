"""`bootstrap` es el único composition root: nadie depende de él salvo `main`."""
from pathlib import Path

from graph import build_graph
from isolated_app import run_isolated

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
    # En un proceso aparte: otro test que importe los workers registraría las tareas por su cuenta.
    celery = run_isolated(
        "import json; from bootstrap.worker import celery_app; "
        "print(json.dumps({'tasks': sorted(celery_app.tasks), "
        "'beat': [entry['task'] for entry in celery_app.conf.beat_schedule.values()]}))"
    )

    expected = {
        "infrastructure.workers.verification_worker.run_verification",
        "infrastructure.workers.scheduler_worker.check_scheduled_verifications",
    }
    assert expected <= set(celery["tasks"]), f"Sin registrar: {sorted(expected - set(celery['tasks']))}"
    assert celery["beat"], "El beat no programa ninguna tarea"
    unknown = sorted(set(celery["beat"]) - set(celery["tasks"]))
    assert not unknown, f"El beat programa tareas sin registrar: {unknown}"
