# SVAES Verification Engine — Technical Reference

The **Verification Engine** is the computational core of SVAES, implemented in **Rust** and exposed as a standalone HTTP microservice. It receives artifacts and verification rules, evaluates every rule and computes the global verdict. It is the only place where the verdict is computed.

---

## Architecture

| Technology | Role |
|---|---|
| **Actix-web 4** | HTTP server (port 8081 by default) |
| **Serde** | JSON serialization and contract validation |
| **log / env_logger** | Logging |

The engine is stateless, has no database access and performs no outbound network I/O. Rules run sequentially.

### Module Map

| Module | Purpose |
|---|---|
| `main.rs` | Entry point. Refuses to start without `ENGINE_API_KEY`. |
| `lib.rs` | Routes and JSON payload limit (32 MB). |
| `auth.rs` | API key middleware; rejects before the body is read. |
| `models.rs` | Request and response contract. |
| `evaluator.rs` | Skips excluded or non-applicable rules, validates parameter types, scopes artifacts by connector and dispatches. |
| `aggregator.rs` | Global verdict. |
| `rules/mod.rs` | `REGISTRY`: id, parameters, connector scoping and function of each rule. |
| `rules/rv01.rs` … `rv10.rs`, `custom_field_check.rs` | One file per rule, with its unit tests. |

`engine/rules.json` is the exported catalog. A Python test compares it with the backend's rule names.

---

## Verification Rules

Parameters go in the rule's `params` object. A parameter of the wrong JSON type makes the rule `NO_EVALUADA`.

| ID | Parameters (defaults) | Behaviour |
|---|---|---|
| RV-01 | — | The artifact list must not be empty. |
| RV-02 | `source_type` (`CODIGO`), `target_type` (`TAREA`), `reference_field` (`task_id`) | Every source artifact must reference an existing target. Not evaluated if there are no source artifacts or none carries the field. |
| RV-03 | `artifact_type` (`TAREA`), `allowed_states` (`DONE`, `CLOSED`), `status_field` (`status`) | Every artifact of the type must be in an allowed state (case-insensitive). Not evaluated without artifacts of the type. |
| RV-04 | `artifact_type` (`TAREA`), `numeric_fields` (`effort`, `estimation`) | Numeric and ≥ 0; an artifact with none of the fields fails. Not evaluated without artifacts or if none has a field. |
| RV-05 | `artifact_type` (`DOCUMENTO`), `accessible_field` (`accessible`) | There must be documents and all must be accessible. |
| RV-06 | `artifact_type` (`DOCUMENTO`), `attribute` (`version`), `expected_value` (release version) | The attribute, or the title, must match the expected value. |
| RV-07 | `artifact_type` (required: `TAREA`, `CAMBIO` or `PLAN`), `marker_field` (`external_registered`) | A marker artifact must exist; `PLAN` only needs to exist. |
| RV-08 | `master_type` (`PLAN`), `master_artifact_id`, `master_field` (`planned_tasks`), `target_type` (`TAREA`) | The IDs declared by the master must match the artifacts of the release. |
| RV-09 | `artifact_type` (`CODIGO`), `reference_fields` (`link`, `branch`), `accessible_field` (`accessible`) | URL and branch format, and accessibility. Not evaluated without artifacts of the type. |
| RV-10 | `artifact_type` (`DOCUMENTO`), `status_field` (`status`), `approved_states` (`APROBADO`, `VALIDADO`, `current`) | At least one artifact must be approved. |
| `custom_field_check` | `artifact_type`, `field` (required), `operator` (`non_empty`), `value` | Declarative condition: `non_empty`, `equals`, `not_equals`, `contains`, `gt`, `gte`, `lt`, `lte`. |

Rules that accept `connector_instance_id` (RV-03 to RV-06, RV-09, RV-10 and `custom_field_check`) only see the artifacts of that connector.

Rule status: `OK`, `ERROR`, `WARNING` or `NO_EVALUADA`.

---

## API Endpoints

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/health` | None | `{"status": "healthy", "service": "svaes-engine", "version": "2.0.0"}` |
| `GET` | `/api/v1/rules` | API key | Rule catalog. |
| `POST` | `/api/v1/verify` | API key | Evaluates the rules against the artifacts. |

Authenticated requests send `X-Engine-Api-Key: <key>`.

---

## Data Structures

### Request (`POST /api/v1/verify`)

```json
{
  "artifacts": [
    { "id": "TASK-001", "artifact_type": "TAREA", "connector_instance_id": "c-1",
      "metadata": { "status": "DONE", "effort": 8 } }
  ],
  "rules": [
    { "instance_id": "r-1", "id": "RV-03", "severity": "OBLIGATORIA",
      "params": { "allowed_states": ["DONE", "CLOSED"] },
      "connector_instance_id": null, "applicable": true }
  ],
  "fetch_errors": [ { "artifact_id": "TASK-002", "artifact_type": "TAREA" } ],
  "release_version": "1.0.0"
}
```

`severity` is `OBLIGATORIA`, `OPCIONAL` or `EXCLUIDA`; any other value is a `400`. `applicable: false` means no connector can feed the rule. `fetch_errors` lists artifacts the backend could not retrieve.

### Response

```json
{
  "verdict": "INCOMPLETA",
  "rule_results": [
    { "instance_id": "r-1", "rule_id": "RV-03", "status": "OK", "message": null }
  ],
  "summary": { "TOTAL": 1, "OK": 1, "ERROR": 0, "WARNING": 0, "NOT_EVALUATED": 0 }
}
```

`message` is a translation key; `message_params` is added when the key has placeholders.

---

## Verdict Aggregation Logic

In order of precedence:

| Condition | Global Verdict |
|---|---|
| Any `OBLIGATORIA` rule in `ERROR` | `NO_VALIDA` |
| Any `OBLIGATORIA` rule `NO_EVALUADA`, any fetch error, or no active rule | `INCOMPLETA` |
| Any `OPCIONAL` rule in `ERROR` or `WARNING` | `CON_ADVERTENCIAS` |
| Otherwise | `VALIDA` |

`EXCLUIDA` rules do not count. The backend stores these as `INVALID`, `INCOMPLETE`, `VALID_WITH_WARNINGS` and `VALID`.

---

## Configuration

| Variable | Default | Description |
|---|---|---|
| `ENGINE_HOST` | `0.0.0.0` | Bind address |
| `ENGINE_PORT` | `8081` | HTTP port |
| `ENGINE_API_KEY` | _(none, required)_ | API key |
| `RUST_LOG` | `info` | Logging level |

### Compilation Profile

The `Cargo.toml` release profile is configured for maximum performance:

```toml
[profile.release]
opt-level = 3
lto = true
codegen-units = 1
```

---

## Integration with the Backend

The FastAPI backend communicates with the engine via HTTP:

1. The Celery worker receives the task and fetches artifact data from the configured connectors.
2. It pseudonymizes the artifact metadata (`features/verification/application/execution/pseudonymizer.py`).
3. It sends `POST /api/v1/verify` with artifacts, rules, fetch errors and release version.
4. The engine evaluates the rules and returns the verdict.
5. The worker persists the `VerificationResult` and updates the release status with that verdict.

---

## Running

### Local Development

```bash
cd engine
cargo run
```

### Docker

```bash
docker build -t svaes-engine engine
docker run -p 8081:8081 -e ENGINE_API_KEY=my-secret-key svaes-engine
```

### Docker Compose (full stack)

```bash
docker compose up --build
```

The engine service is included in all compose files and communicates internally with the API and worker services.

---

## Testing

Unit tests live next to each module (`#[cfg(test)]`), following the **Plan de Pruebas** (ISO 29119-4). Contract, fail-closed and HTTP tests are in `engine/tests/fail_closed.rs`. CI also runs `cargo fmt --check`, `cargo clippy -D warnings` and `cargo audit`.

Engine latency is exercised end-to-end by `RustEngineUser` in `tests/performance/locustfile.py` against the running engine.

### Python Integration Tests

Python-level integration tests in `tests/integration/` cover the full verification flow, release lifecycle, rate limiting, resilience, release migration, and API key auth (27 cases: TC-INT-*, TC-API-AUTH-*). These run against the FastAPI app via ASGI transport with ephemeral PostgreSQL + Redis containers.

```powershell
# Windows (PowerShell 7+) — full automation
.\scripts\run_integration_tests.ps1
```

### Run Commands (Rust)

```bash
cargo test                              # All unit tests
cargo test -- --nocapture                # With stdout/stderr output
```

---

*Last updated: December 2026 — Adrian Martinez Fuentes*
