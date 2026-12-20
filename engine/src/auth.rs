use actix_web::body::{BoxBody, EitherBody, MessageBody};
use actix_web::dev::{ServiceRequest, ServiceResponse};
use actix_web::http::header::HeaderMap;
use actix_web::middleware::Next;
use actix_web::{Error, HttpResponse, web};

use crate::AppState;

pub const API_KEY_HEADER: &str = "X-Engine-Api-Key";

/// Comparación sin salida temprana. Sin clave configurada no se autoriza nada.
pub fn is_authorized(headers: &HeaderMap, expected: &str) -> bool {
    if expected.is_empty() {
        return false;
    }
    let provided = headers
        .get(API_KEY_HEADER)
        .map(|v| v.as_bytes())
        .unwrap_or_default();
    let mut diff = provided.len() ^ expected.len();
    for (i, byte) in expected.bytes().enumerate() {
        diff |= usize::from(byte ^ provided.get(i).copied().unwrap_or(0));
    }
    diff == 0
}

/// Rechaza la petición antes de leer o parsear el cuerpo.
pub async fn require_api_key(
    req: ServiceRequest,
    next: Next<impl MessageBody + 'static>,
) -> Result<ServiceResponse<EitherBody<impl MessageBody, BoxBody>>, Error> {
    let authorized = req
        .app_data::<web::Data<AppState>>()
        .is_some_and(|state| is_authorized(req.headers(), &state.api_key));

    if authorized {
        Ok(next.call(req).await?.map_into_left_body())
    } else {
        log::warn!("rejected unauthenticated request to {}", req.path());
        let response =
            HttpResponse::Unauthorized().json(serde_json::json!({"error": "Unauthorized"}));
        Ok(req.into_response(response).map_into_right_body())
    }
}
