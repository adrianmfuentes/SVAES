# Unit Tests — Plan de Pruebas

> **TFG terminado** (30/06/2026) · **TFM en curso** (Máster en Ingeniería Web, Universidad de Oviedo) — 342 unit tests across 17 files.

Isolated component tests. All dependencies (repos, HTTP, task queue) are mocked via `unittest.mock.AsyncMock`. No database or external services needed.

Coverage target: **>= 80%** of `api/src/` lines (total), keeping one test per test plan ID.

## Structure

| File | Tests | Covers |
|---|---|---|
| `test_services.py` | 81 | Application service layer: auth, users, releases, organizations, notifications, API keys, connectors |
| `test_routers.py` | 79 | FastAPI endpoints, incl. `TC-UNI-API-*` |
| `test_repositories.py` | 77 | SQLAlchemy repository implementations |
| `connectors/test_connectors.py` | 45 | Connector implementations, IDs `TC-UNI-CON-*` |
| `test_core.py` | 24 | Admin bootstrap, DI factories, access guards, rate limiting |
| `connectors/test_generic_connector.py` | 5 | Generic HTTP connector |
| `notifications/test_notifications.py` | 4 | Notification channels |
| `reporting/test_export_service.py` | 4 | PDF/CSV export |
| `test_email.py` | 4 | Transactional emails |
| `tests_repositories/test_artifact_repository.py` | 4 | Artifact repository |
| `verification/test_scheduler_worker.py` | 4 | Scheduled verifications |
| `test_middleware.py` | 3 | Rate limiting, JWT, password hasher |
| `test_use_cases_core.py` | 3 | Encryption, pseudonymization, verdicts |
| `verification/test_notify_result.py` | 2 | Result notifications |
| `identity/test_access_request_transaction.py` | 1 | Access request transaction |
| `test_seed_demo.py` | 1 | Demo data seed |
| `verification/test_celery_task_queue.py` | 1 | Celery task queue adapter |

`conftest.py` sets env vars (SQLite in-memory, test secrets), a mock async engine, and the Python path.

Rust inline unit tests live under `engine/src/` (RV-01–RV-10 + custom rule + aggregator) with `#[cfg(test)]` — see [engine/README.md](../../engine/README.md#tests-del-motor).

## Naming convention

Where a test traces to a formal Plan de Pruebas case, the method is named `test_tc_<level>_<category>_<num>_<description>` (ISO 29119-4), e.g. `test_tc_uni_con_01_valid_credentials_gitlab_returns_true` in `connectors/test_connectors.py`. Most of the suite is ordinary branch-coverage testing without a formal case ID.

## Run

```bash
# All unit tests
pytest tests/unit/ -v -m unit

# Specific module
pytest tests/unit/test_routers.py -v

# With coverage
pytest tests/unit/ --cov=api/src --cov-report=term --cov-report=xml

# Full suite with coverage
pytest tests/unit/ tests/integration/ tests/security/ --cov=api/src --cov-report=term

# Rust tests
cargo test
```

See [tests/README.md](../README.md) for coverage exclusions and project-wide configuration.
