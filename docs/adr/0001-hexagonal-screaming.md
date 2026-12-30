# ADR 0001: Strict hexagonal architecture with Screaming Architecture

**Date:** 2026-12-24
**Status:** Accepted

## Context

The API was described as hexagonal, but the dependency rules were only partly checked:

- feature routers and containers imported `bootstrap`, and containers imported other features' infrastructure;
- `shared` re-exported ORM models of `verification`;
- there were 16 dependencies between features (domain or application), 4 of them mutual;
- no test detected cycles or resolved relative imports;
- use cases were grouped in `*_service.py` classes, so the code did not show what the system does.

## Options

| | Option | Cost | Limitation |
|---|---|---|---|
| A | Enforce boundaries only, freeze existing cycles | low | cycles remain |
| B | A, plus independent features and a partial split | medium | some generic names remain |
| C | B, plus one use case per intention everywhere | high | many tests to adapt |

## Decision

Option C.

Dependency rules:

1. `domain` depends only on the standard library and `shared.domain`.
2. `application` depends on its own `domain` and on `shared.{domain,application}`.
3. `infrastructure` depends on its own layers and on `shared`.
4. `features.X` never imports `features.Y`.
5. `shared` never imports `features`; nothing imports `bootstrap` except `main`.

Conventions:

- `bootstrap` is the only composition root. Routers get their use cases from the feature's own provider,
  which reads `app.state`; `bootstrap` fills it.
- A feature that needs another one declares a port and its DTOs. The adapter lives in `bootstrap/adapters/`.
  Only enums and identifiers that are really common go to `shared.domain`.
- `application/<capability>/<intention>.py` holds one class with `execute()`. No `*Service` classes.
- No exception lists in the architecture checks.

## Verification

| Check | Where |
|---|---|
| Layers, rules 1-5 | `import-linter` contracts in `api/pyproject.toml` |
| Allow-list for `domain` and `application` | `tests/architecture/test_backend_imports.py` |
| No cycles between modules | `tests/architecture/test_no_cycles.py` |
| Independent features, no cycles between packages | `tests/architecture/test_feature_independence.py` |
| Single composition root, Celery task registration | `tests/architecture/test_composition_root.py` |
| No services in `application` | `tests/architecture/test_use_cases.py` |
| HTTP contract unchanged | `tests/architecture/test_openapi_contract.py` |
| Authorization guards per route unchanged | `tests/architecture/test_route_guards.py` |

CI runs both the tests and `lint-imports`. If an HTTP contract change is intended, regenerate
`tests/architecture/openapi.snapshot.json` as described in that test.

## Consequences

- A forbidden dependency fails the build and names the offending module.
- More files, each small and named after what it does.
- Collaboration between features costs a port and an adapter, which is deliberate friction.
- HTTP routes, schemas, database and behaviour are unchanged.
- Celery now starts from `bootstrap.worker`; task names are unchanged, so queued messages stay valid.
