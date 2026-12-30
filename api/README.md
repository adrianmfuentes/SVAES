# SVAES API

> **TFG terminado** (30/06/2026) · **TFM en curso** (Máster en Ingeniería Web, Universidad de Oviedo) — FastAPI backend for the SVAES system (Sistema de Verificación Automática de Entregas de Software).

## Description

RESTful API for managing organisations, projects, releases, and artifact verification. Implements hexagonal architecture (Ports & Adapters) with JWT authentication and role-based access control (RBAC).

## Architecture

Hexagonal (Ports & Adapters) organised by business capability (Screaming Architecture).

```
api/src/
├── main.py                  # ASGI entry point: create_app()
├── bootstrap/               # Composition root (the only package that knows every feature)
│   ├── application.py       # FastAPI app, lifespan, exception handlers
│   ├── worker.py            # Celery entry point (worker and beat)
│   ├── containers/          # Builds the use cases of each feature
│   ├── adapters/            # Implements a feature's ports with another feature
│   └── workers/             # Celery tasks
├── features/                # audit, connectors, feedback, identity, notifications,
│   └── <feature>/           # organizations, projects_releases, reporting, verification
│       ├── domain/          # Entities and rules (standard library + shared.domain)
│       ├── application/
│       │   ├── ports/       # Interfaces the feature needs
│       │   └── <capability>/<intention>.py   # One use case per file, `execute()`
│       └── infrastructure/  # HTTP routers, persistence, external gateways
└── shared/                  # Cross-cutting domain, ports and adapters (never imports features)
```

Rules, all enforced by `tests/architecture` and `lint-imports`:

1. `domain` depends only on the standard library and `shared.domain`.
2. `application` depends on its own `domain` and on `shared.{domain,application}`.
3. `infrastructure` depends on its own layers and on `shared`.
4. A feature never imports another feature: it declares a port and `bootstrap/adapters/` implements it.
5. `shared` never imports features; only `main` imports `bootstrap`.

There are no import cycles between modules or packages, and no `*Service` classes in `application`.
Adding a use case: `application/<capability>/<intention>.py`, wire it in `bootstrap/containers/<feature>.py`
and expose it through the feature's `infrastructure/api/providers.py`.

```bash
# from the repository root
uv run --project api --extra dev pytest tests/architecture
PYTHONPATH=api/src uv run --project api --extra dev lint-imports --config api/pyproject.toml
```

Decision record: [ADR 0001](../docs/adr/0001-hexagonal-screaming.md).

## Features

- Hexagonal architecture with input/output ports
- JWT authentication with refresh tokens
- TOTP two-factor authentication (2FA) via pyotp + segno
- RBAC with 3 role levels (OPERATOR, MANAGER, ADMIN) and 20 granular permissions
- Multi-tenancy with organisation-level isolation
- Account deletion with automatic ownership transfer
- Rate limiting per endpoint (slowapi)
- GDPR-compliant audit logging (audit_log table)
- PII pseudonymisation in verification pipeline

## Documentation

Full API documentation: [docs/api/reference.md](../docs/api/reference.md)

Additional guides:
- [Testing](../docs/development/testing.md)
- [Deployment](../docs/DEPLOY.md)
- [Postman](../docs/api/postman/README.md)

## Usage

```bash
cd api
uvicorn main:app --app-dir src --reload
# Celery (with PYTHONPATH=src)
celery -A bootstrap.worker worker
celery -A bootstrap.worker beat
```

## Main Endpoints

| Router | Prefix | Description |
|--------|--------|-------------|
| Auth | `/api/v1/auth` | Login, 2FA verify, register, refresh, logout |
| Users | `/api/v1/users` | Profile, password, data export, account deletion |
| Organizations | `/api/v1/organizations` | Organizations and projects |
| Releases | `/api/v1/releases` | Release management, artifacts, PDF/CSV export |
| Connectors | `/api/v1/connectors` | External connectors (20 implementations) |
| Profiles | `/api/v1/profiles` | Verification profiles and rules |
| Tasks | `/api/v1/tasks` | Async task status |
| Custom Roles | `/api/v1/roles` | Custom role CRUD |
| Dashboard | `/api/v1/dashboard` | Metrics |
| API Keys | `/api/v1/api-keys` | Programmatic CI/CD access |
| Templates | `/api/v1/templates` | Release templates |
| Notifications | `/api/v1/notifications` | Channel config and preferences |
| Admin | `/api/v1/admin` | User management, rules reload (ADMIN only) |
| Audit | `/api/v1/audit` | Audit log viewer (MANAGER+) |
| Access Requests | `/api/v1/access-requests` | Access request submissions and approval |
