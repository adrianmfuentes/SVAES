# Tests — Plan de Pruebas (ISO 29119-4)

> **TFG terminado** (30/06/2026) · **TFM en curso** (Máster en Ingeniería Web, Universidad de Oviedo) — La suite se redujo después de la entrega: un test por ID del plan y al menos un 80 % de líneas en API, web y motor.

All tests follow a structured **Plan de Pruebas** with unique test case identifiers.

```
unit/           Unit tests — 342 (TC-UNI-*): services, connectors, endpoints, repositories
architecture/   Import boundaries — 2
integration/    Integration tests — 27 (TC-INT-*): full flow, rate limit, resilience, state transitions, API keys
security/       Security tests — 5 (TC-SEC-*): brute force, JWT, SQLi, XSS, credential encryption
performance/    Performance tests — 47 pytest + 4 Locust user classes
acceptance/     E2E acceptance tests — 12 pytest + 21 Cypress (TC-ACP-*): visual, multi-res, forms, usability
```

Counts are declared tests; parametrized tests and loops produce more executions.

| Level | Tests | Technique |
|---|---|---|
| TC-UNI (API) | 342 | Branch Coverage, CE+VL, Base Choice |
| TC-UNI-FE (web) | 174 | Angular/Vitest, `web/src/**/*.spec.ts` |
| TC-INT | 27 | Flow, Limit, Resilience, State Transition, Migration, API Key Auth |
| TC-SEC | 5 | Auth, Injection, Encryption |
| TC-PER | 47 + 4 | pytest (RNF/coverage/security) + Locust load |
| TC-ACP | 12 + 21 | Cypress E2E + Usability |
| Architecture | 2 | Import boundaries |
| Engine | 47 | Rust: `#[cfg(test)]` in `engine/src/` and `engine/tests/fail_closed.rs` |

## Run

### Python

```bash
# Unit tests
pytest tests/unit/ -v -m unit

# Security tests
pytest tests/security/ -v -m security

# Full suite with coverage
pytest tests/unit/ tests/integration/ tests/security/ --cov=api/src --cov-report=term --cov-report=xml
```

### Integration tests (recommended: one-command script)

```powershell
.\scripts\run_integration_tests.ps1
```

The script spins up ephemeral PostgreSQL + Redis containers via `docker-compose.test.yml`, runs all integration tests, and tears down automatically.

Manual alternative:

```bash
pytest tests/integration/ -v -m integration
```

### E2E (acceptance)

```bash
npx cypress run --config-file tests/acceptance/cypress.config.js
```

### Engine (Rust)

```bash
cargo test                          # Inline tests + engine/tests/

# Cobertura Rust
.\scripts\run_rust_coverage.ps1     # cargo llvm-cov con exclusiones configuradas
```
