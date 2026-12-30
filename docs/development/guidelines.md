# AGENTS.md — Guide for AI Agents

> This file describes the project context, repository conventions, and
> operational instructions that AI agents (Copilot, Claude, Cursor,
> etc.) must follow when working on this code.

---

## 1. Project Description

**SVAES** (Automatic Software Delivery Verification System) is a generic
academic platform that automates the validation of software *releases* against a
configurable set of verification rules (RV-01 to RV-10).

The project started as the Final Degree Project (TFG) of **Adrian Martinez Fuentes (UO295454)**
(Software Engineering, University of Oviedo, EII) and continues as his Master's Thesis (TFM,
Master in Web Engineering, Cybersecurity specialisation): "Semantic verification of software
deliveries using local language models: an extension of SVAES".

**There is no real production environment.** All external connectors (GitLab, Jira, etc.)
are reference connectors implementing the `IConnector` port; they are not mandatory
dependencies of the core.

---

## 2. Technology Stack

| Layer | Technology | Minimum Version |
|---|---|---|
| API backend | FastAPI (Python) | 0.136 |
| Domain logic | Python | 3.11 |
| Database | PostgreSQL | 16 |
| ORM / migrations | SQLAlchemy + Alembic | 2.x / 1.x |
| Verification engine | Rust (Actix-web + Rayon) | 1.77 (Implemented — full engine with parallel rule evaluation) |
| Task queue | Celery + Redis | 5.x / 7.x (worker implemented) |
| Frontend | Angular + TypeScript | Angular 21 (implemented) |
| Containers | Docker + Docker Compose | 25 / 2.x |

---

## 3. Repository Structure

```
svaes/
├── api/                       # FastAPI — full code
│   ├── src/
│   │   ├── bootstrap/         # Composition root and Celery tasks
│   │   ├── features/          # <feature>/{domain,application,infrastructure}
│   │   ├── shared/            # Cross-cutting domain, ports and adapters
│   │   └── main.py
│   ├── alembic/              # DB migrations
│   ├── tests/                # API-specific tests
│   └── pyproject.toml
├── engine/                    # Rust verification engine (full with parallel evaluator and 10 rules)
│   └── src/
├── web/                       # Angular SPA (implemented)
│   ├── src/app/features/      # auth, dashboard, releases, connectors, admin, profile, logs, …
│   ├── src/app/core/          # services, guards, interceptors, i18n
│   └── src/assets/i18n/       # en.json, es.json
├── docs/
│   ├── api/                   # API documentation
│   ├── engine/                # Engine documentation
│   ├── development/           # Developer specifications & guidelines
│   └── security/              # Security audit documentation
├── scripts/                   # Auxiliary scripts
├── docker-compose.yml         # Services: postgres, redis, engine, api, worker, web
└── tests/                     # Full test suite (Plan de Pruebas — ISO 29119-4)
    ├── unit/                  # 1,238 cases (TC-UNI-*): services branch coverage, connectors CE+VL, endpoints Base Choice, repositories, use cases
    ├── integration/           # 27 cases (TC-INT-*, TC-API-AUTH-*): full flow, rate limit, resilience, state transitions, API key auth
    ├── performance/           # 47 pytest cases + 4 Locust user classes
    ├── security/              # 5 cases (TC-SEC-*): brute force, JWT, SQLi, XSS, credential encryption
    └── acceptance/            # 12 pytest + 43 Cypress cases (TC-ACP-*): visual, multi-res, forms, usability
```

**Current status:**
- FastAPI backend complete in `api/src/`
- Celery worker implemented (`api/src/bootstrap/worker.py`)
- Rust verification engine complete (`engine/src/` — evaluator, aggregator, 10 rules RV-01 to RV-10)
- Angular frontend implemented (`web/`) — features: auth (login + 2FA + activate), dashboard, releases, connectors, profiles, admin, logs, profile, landing, legal, access-request, system
- i18n: ES/EN via `TranslationService` + `TranslatePipe`; JSON files in `web/src/assets/i18n/`
- TOTP 2FA: pyotp + segno; migration `m1n2o3p4q5r6`; two-step login flow in frontend
- GDPR compliance: audit_log table, consent fields, pseudonymiser in verification worker
- Routers registered: auth, users, organizations, projects, releases, connectors, profiles, tasks, custom_roles, dashboard, api_keys, templates, notifications, admin, audit, access_requests

---

## 4. Design Principles — rules the agent MUST follow

1. **Dependency rule (Clean Architecture):** code dependencies can only
   point inward. `domain/` imports nothing from `application/` or
   `infrastructure/`. Any change violating this rule must be rejected.

2. **Mandatory genericity:** the system core cannot be coupled to any
   specific external tool. All integration is done by implementing `IConnector`.

3. **Verification engine:** the Rust engine resides in `engine/` and communicates with the
   backend via HTTP (configurable via `ENGINE_URL`). The engine is fully implemented
   with a parallel evaluator (Rayon) and the 10 rules RV-01…RV-10. No DB access or connector logic
   should be added inside the engine.

4. **Multi-tenancy:** all repositories and use cases must mandatorily filter
   by `organization_id`. An agent must not generate code that accesses data from another
   organization.

5. **RBAC:** roles are `U2` (OPERATOR, standard) `< U4` (MANAGER, org-level) `< U3` (ADMIN, global). There is no `U1`. The agent must respect the corresponding guards on every new endpoint.

6. **No references to Indra, Multideployment, or Flask:** these contexts are obsolete.
   If they appear in any existing file, they must be removed or generalized.

---

## 5. Code Conventions

### Python (backend — api/src/)
- Formatting: **Black** + **isort**. Maximum line length: 88.
- Types: all functions must be annotated. **Pydantic v2** is used for models.
- Tests: **pytest**. Minimum target coverage: 70% total, >= 80% in `domain/` and `application/`.
- Alembic migrations: one file per schema change, with a descriptive message.
- Internal structure of `src/`:
  ```
  src/
  ├── bootstrap/        # containers/, adapters/, workers/, application.py, worker.py
  ├── features/<name>/  # domain/, application/{ports,<capability>}/, infrastructure/
  ├── shared/           # domain/, application/, infrastructure/
  └── main.py
  ```

### TypeScript (frontend — web/)
- Formatting: **Prettier** + **ESLint** (angular-eslint).
- Standalone components (Angular 17+).

### Rust (engine — engine/)
- Formatting: **rustfmt** (default configuration).
- No `unsafe` unless documentedly justified.
- Unit tests within the same module (`#[cfg(test)]`).

### Git
- Branches: `main` (stable), `dev` (integration), `feat/<name>`, `fix/<name>`.
- Commits in **English**, Conventional Commits format:
  `feat(api): add RV-07 traceability rule`.
- No direct push to `main`.

---

## 6. Tasks the agent can perform without confirmation

- Read and analyze any file in the repository.
- Propose or generate new code that respects the principles in section 4.
- Write or update unit tests.
- Generate Alembic migrations from SQLAlchemy model changes.
- Update the OpenAPI specification when endpoints are added.
- Update this file or `specifications.md` / `api/reference.md` to reflect approved changes.

## 7. Tasks requiring explicit developer confirmation

- Modify the database schema (tables, columns, enum types).
- Change the HTTP interface between backend and engine.
- Add new dependencies (`pyproject.toml`, `Cargo.toml`, `package.json`).
- Remove or rename ports (`IConnector`, `IReleaseRepository`, etc.).
- Any change to the verdict aggregation logic (section 4 of `SPECS.md`).

---

## 8. What the agent MUST NOT do

- Add network calls inside `domain/`.
- Instantiate concrete connectors inside use cases.
- Import one feature from another, or group use cases in `*Service` classes
  (see [ADR 0001](../adr/0001-hexagonal-screaming.md); enforced by `tests/architecture`).
- Hardcode external tool names (Jira, GitLab, Confluence…) outside of
  `features/connectors/`.
- Generate code that omits the `organization_id` filter.
- Modify `verification_result` to be mutable after creation.

---

## 9. Testing Conventions

All tests follow the **Plan de Pruebas** structured according to **ISO 29119-4**. Each test case has a unique identifier: `TC-{NIVEL}-{CATEGORIA}-{NUM}`.

### Unit tests (`tests/unit/`)

```
tests/unit/
├── conftest.py                    # Env vars, async engine mock, Python path
├── test_connectors_optimized.py   # TC-UNI-CON-01…06: connectors (CE+VL)
└── test_releases_endpoint.py      # TC-UNI-API-00…07: endpoints (Base Choice)
```

- One file per test group with multiple related test cases.
- One class per test category: `class Test<Category>`
- Methods: `test_tc_<level>_<cat>_<num>_<description>` following ISO 29119-4
- Domain entities and application commands are **never** mocked.

### Integration tests (`tests/integration/`)

2 Python test files (16 cases) + 8 Rust HTTP pipeline tests. Real PostgreSQL + Redis via ephemeral Docker containers.

```powershell
# One-command script (spins up infra, runs tests, tears down)
.\scripts\run_integration_tests.ps1
```

### Rust tests

Unit tests are inline under `#[cfg(test)]` in `business_rules.rs`, `custom_field_check.rs`, and `aggregator.rs` (86 cases). There is no separate HTTP-integration or benchmark suite — engine latency is exercised indirectly by `RustEngineUser` in `tests/performance/locustfile.py`.

```bash
cargo test                              # All unit tests
```

---

## 10. Routers

Each feature keeps its routers in `features/<feature>/infrastructure/api/`, named after the capability
they expose. They are collected in `api/src/bootstrap/routers.py` and registered by
`api/src/bootstrap/application.py`. The endpoint map is in [api/reference.md](../api/reference.md).

---

*Last updated: June 2026 — Adrian Martinez Fuentes (UO295454)*
