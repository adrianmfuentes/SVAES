# SVAES Engine — Motor de Verificación de Artefactos

> **TFG terminado** (30/06/2026) · **TFM en curso** (Máster en Ingeniería Web, Universidad de Oviedo) — Motor de verificación de artefactos de software escrito en Rust.

Motor de verificacion de artefactos de software escrito en Rust. Recibe un payload JSON con artefactos y reglas de verificacion, evalua todas las reglas en paralelo y devuelve un veredicto global junto con los resultados detallados de cada regla.

## Arquitectura

El motor es **stateless** (Actix-web, puerto 8081) y es el unico que calcula el veredicto. No accede a bases de datos ni a la red.

| Modulo | Descripcion |
|--------|-------------|
| `main.rs` | Arranque; exige `ENGINE_API_KEY`. |
| `lib.rs` | Rutas y limite de payload (32 MB). |
| `auth.rs` | Middleware de API key, previo a leer el cuerpo. |
| `models.rs` | Contrato de entrada y salida. |
| `evaluator.rs` | Filtra por conector, valida tipos de parametros y despacha. |
| `aggregator.rs` | Veredicto global. |
| `rules/` | Un fichero por regla y `REGISTRY` en `mod.rs`; `rules.json` es su catalogo exportado. |

## Reglas de Verificacion

Cada regla recibe parametros configurables via `params` (JSON) en el payload y opera con valores por defecto documentados en su implementacion.

| ID | Nombre | Severidad por defecto | Descripcion |
|----|--------|-----------------------|-------------|
| RV-01 | Existencia de artefactos | OBLIGATORIA | La lista de artefactos no puede estar vacia. |
| RV-02 | Trazabilidad entre artefactos | OBLIGATORIA | Verifica que los artefactos de tipo `CODIGO` referencien tareas (`TAREA`) existentes mediante un campo de referencia. |
| RV-03 | Validacion de estados | OBLIGATORIA | Todos los artefactos de un tipo deben tener un campo de estado con un valor permitido (ej: `DONE`, `CLOSED`). |
| RV-04 | Integridad de campos numericos | OBLIGATORIA | Los campos numericos (ej: `effort`, `estimation`) deben ser no nulos, numericos y >= 0. |
| RV-05 | Disponibilidad de tipo | OBLIGATORIA | Debe existir al menos un artefacto de un tipo dado con un campo de accesibilidad a `true` (ej: `DOCUMENTO` accesible). |
| RV-06 | Coherencia de atributos | OPCIONAL | Compara un atributo de metadatos (ej: `version`) entre artefactos del mismo tipo contra un valor esperado. |
| RV-07 | Registro externo | OBLIGATORIA | Busca un artefacto marcador que indique registro externo completado (ej: `PLAN` con `external_registered`). |
| RV-08 | Alineacion de listas | OBLIGATORIA | Compara los IDs declarados en un artefacto maestro contra los IDs reales de artefactos en el payload. |
| RV-09 | Validacion de referencias | OPCIONAL | Valida el formato de URLs y nombres de rama, y verifica accesibilidad. |
| RV-10 | Aprobacion final | OBLIGATORIA | Al menos un artefacto de un tipo debe tener un estado de aprobacion (ej: `APROBADO`, `VALIDADO`). |

## Regla personalizada

| ID | Nombre | Severidad por defecto | Descripcion |
|----|--------|-----------------------|-------------|
| `custom_field_check` | Regla personalizada | configurable | Condicion declarativa generica (`field`/`operator`/`value`) sobre un campo de metadata, definida por el usuario desde un perfil sin necesidad de escribir Rust. |

## Estructuras de Datos

### Payload de entrada (`POST /api/v1/verify`)

```json
{
  "artifacts": [
    {
      "id": "TASK-001",
      "artifact_type": "TAREA",
      "metadata": { "status": "DONE", "effort": 8 }
    }
  ],
  "rules": [
    {
      "id": "RV-03",
      "severity": "OBLIGATORIA",
      "params": { "artifact_type": "TAREA", "status_field": "status", "allowed_states": ["DONE", "CLOSED"] }
    }
  ]
}
```

### Respuesta

```json
{
  "verdict": "VALIDA",
  "rule_results": [
    {
      "rule_id": "RV-03",
      "status": "OK",
      "message": "Todos los artefactos tipo TAREA tienen un estado valido."
    }
  ],
  "summary": "Verificacion completada: todas las reglas OBLIGATORIAS pasaron."
}
```

### Veredicto

Precedencia:

1. `NO_VALIDA`: alguna regla `OBLIGATORIA` en `ERROR`.
2. `INCOMPLETA`: alguna `OBLIGATORIA` en `NO_EVALUADA`, algun elemento en `fetch_errors`, o ninguna regla activa.
3. `CON_ADVERTENCIAS`: alguna `OPCIONAL` en `ERROR` o `WARNING`.
4. `VALIDA`: el resto.

Las reglas `EXCLUIDA` no computan. Campos opcionales del payload: `fetch_errors`, `release_version`, `artifacts[].connector_instance_id` y `rules[].{instance_id, connector_instance_id, applicable}`. Cada resultado devuelve su `instance_id` y `summary` trae los contadores `TOTAL`, `OK`, `ERROR`, `WARNING`, `NOT_EVALUATED`.

## Configuracion

Variables de entorno:

| Variable | Descripcion | Valor por defecto |
|----------|-------------|-------------------|
| `ENGINE_HOST` | Direccion de escucha | `0.0.0.0` |
| `ENGINE_PORT` | Puerto HTTP | `8081` |
| `ENGINE_API_KEY` | Clave API (obligatoria) | _(sin valor por defecto)_ |
| `RUST_LOG` | Nivel de logging | `info` |

## Uso

### Desarrollo local

```bash
cd engine
cargo run
```

### Docker

```bash
docker build -t svaes-engine engine
docker run -p 8081:8081 --env ENGINE_API_KEY=mi-clave svaes-engine
```

### Endpoints

| Metodo | Ruta | Descripcion |
|--------|------|-------------|
| `GET` | `/health` | Health check del motor |
| `POST` | `/api/v1/verify` | Evaluacion de reglas de verificacion |

### Autenticacion

Todo `/api/v1/*` (`POST /verify`, `GET /rules`) exige la cabecera:

```
X-Engine-Api-Key: mi-clave
```

## Tests del Motor

Tests unitarios en cada modulo (`#[cfg(test)]`) y tests de contrato y HTTP en `tests/fail_closed.rs`. CI ejecuta ademas `cargo fmt --check`, `cargo clippy -D warnings` y `cargo audit`. Si cambia `REGISTRY`, regenerar `rules.json`.

Todos los tests del motor siguen el **Plan de Pruebas** conforme a **ISO 29119-4**.

### Ejecutar tests

```bash
cargo test                          # Unit tests del motor
cargo test -- --nocapture           # Con salida de logs
```

### Cobertura del motor (cargo llvm-cov)

```bash
# Requiere: cargo install cargo-llvm-cov
cargo llvm-cov --workspace --lcov --output-path coverage/engine.lcov \
    --ignore-filename-regex "main\.rs$" \
    --ignore-filename-regex "mod\.rs$"
```

Tambien disponible via script: `..\scripts\run_rust_coverage.ps1`

## Documentacion Tecnica

Documentacion tecnica completa: [docs/engine/reference.md](../docs/engine/reference.md)
