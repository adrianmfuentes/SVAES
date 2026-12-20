use actix_web::{HttpResponse, Responder, get, middleware, post, web};

pub mod aggregator;
pub mod auth;
pub mod evaluator;
pub mod models;
pub mod rules;

pub use models::{
    Artifact, EngineResult, FetchError, RuleEvaluation, RuleResult, RuleStatus, Severity, Verdict,
    VerificationPayload, VerificationRule,
};

/// Una entrega grande supera con holgura los 2 MB que admite actix por defecto.
pub const MAX_PAYLOAD_BYTES: usize = 32 * 1024 * 1024;

pub struct AppState {
    pub api_key: String,
}

/// Rutas del servicio; `/health` es la única sin autenticación.
pub fn configure(cfg: &mut web::ServiceConfig) {
    cfg.app_data(web::JsonConfig::default().limit(MAX_PAYLOAD_BYTES))
        .service(health_handler)
        .service(
            web::scope("/api/v1")
                .wrap(middleware::from_fn(auth::require_api_key))
                .service(verify_handler)
                .service(rules_handler),
        );
}

#[get("/health")]
async fn health_handler() -> impl Responder {
    HttpResponse::Ok().json(serde_json::json!({
        "status": "healthy",
        "service": "svaes-engine",
        "version": env!("CARGO_PKG_VERSION")
    }))
}

#[get("/rules")]
async fn rules_handler() -> impl Responder {
    HttpResponse::Ok().json(rules::REGISTRY)
}

#[post("/verify")]
async fn verify_handler(payload: web::Json<models::VerificationPayload>) -> impl Responder {
    let payload = payload.into_inner();
    let artifacts = payload.artifacts.len();
    let result = evaluator::evaluate(payload);
    log::info!(
        "verification done: artifacts={artifacts} rules={} verdict={:?}",
        result.summary.total,
        result.verdict
    );
    HttpResponse::Ok().json(result)
}
