"""Punto de entrada de Celery (`celery -A bootstrap.worker worker|beat`).

Importar los módulos de `bootstrap.workers` registra sus tareas, ya compuestas,
en la aplicación Celery de `shared`.
"""
from bootstrap.workers import scheduler_worker, verification_worker
from shared.infrastructure.queue.celery_app import celery_app

__all__ = ["celery_app", "scheduler_worker", "verification_worker"]
