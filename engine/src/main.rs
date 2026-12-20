use actix_web::{App, HttpServer, web};
use std::env;
use svaes_engine::{AppState, configure};

#[actix_web::main]
async fn main() -> std::io::Result<()> {
    env_logger::Builder::from_env(env_logger::Env::default().default_filter_or("info")).init();

    let host = env::var("ENGINE_HOST").unwrap_or_else(|_| "0.0.0.0".to_string());
    let port = env::var("ENGINE_PORT")
        .ok()
        .and_then(|p| p.parse::<u16>().ok())
        .unwrap_or(8081);
    let api_key = env::var("ENGINE_API_KEY").unwrap_or_default();

    if api_key.is_empty() {
        return Err(std::io::Error::other("ENGINE_API_KEY is required"));
    }

    log::info!(
        "SVAES Engine v{} listening on {host}:{port}",
        env!("CARGO_PKG_VERSION")
    );
    let state = web::Data::new(AppState { api_key });

    HttpServer::new(move || App::new().app_data(state.clone()).configure(configure))
        .bind((host, port))?
        .run()
        .await
}
