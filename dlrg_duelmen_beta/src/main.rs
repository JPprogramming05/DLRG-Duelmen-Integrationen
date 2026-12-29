use axum::{
    Json, Router,
    extract::{DefaultBodyLimit, State},
    http::{HeaderMap, StatusCode},
    routing::{get, post},
};
use dlrg_duelmen_service::{PROTOCOL, Request, Response, evaluate};
use serde_json::{Value, json};
use std::{env, sync::Arc};
use subtle::ConstantTimeEq;

async fn health() -> Json<Value> {
    Json(json!({"engine": "rust", "protocol": PROTOCOL, "version": env!("CARGO_PKG_VERSION")}))
}

async fn compute(
    State(token): State<Arc<String>>,
    headers: HeaderMap,
    Json(request): Json<Request>,
) -> Result<Json<Response>, (StatusCode, Json<Value>)> {
    let provided = headers
        .get("authorization")
        .and_then(|v| v.to_str().ok())
        .and_then(|v| v.strip_prefix("Bearer "))
        .unwrap_or_default();
    if !bool::from(provided.as_bytes().ct_eq(token.as_bytes())) {
        return Err((
            StatusCode::UNAUTHORIZED,
            Json(json!({"error": "unauthorized"})),
        ));
    }
    // CPU work never occupies the HTTP runtime. Inputs and errors are never logged.
    let response = tokio::task::spawn_blocking(move || evaluate(request))
        .await
        .map_err(|_| {
            (
                StatusCode::INTERNAL_SERVER_ERROR,
                Json(json!({"error": "evaluation_failed"})),
            )
        })?
        .map_err(|code| (StatusCode::BAD_REQUEST, Json(json!({"error": code}))))?;
    Ok(Json(response))
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let options: Value = std::fs::read_to_string("/data/options.json")
        .ok()
        .and_then(|text| serde_json::from_str(&text).ok())
        .unwrap_or_else(|| json!({}));
    let token = env::var("DLRG_BACKEND_TOKEN")
        .ok()
        .or_else(|| options["token"].as_str().map(str::to_owned))
        .unwrap_or_default();
    if token.len() < 32 || !token.is_ascii() || token.bytes().any(|c| c.is_ascii_whitespace()) {
        return Err("Bitte in der App-Konfiguration einen Schlüssel mit mindestens 32 ASCII-Zeichen ohne Leerzeichen setzen.".into());
    }
    let app = Router::new()
        .route("/health", get(health))
        .route("/v1/evaluate", post(compute))
        .layer(DefaultBodyLimit::max(16 * 1024 * 1024))
        .with_state(Arc::new(token));
    let address = env::var("DLRG_BACKEND_BIND").unwrap_or_else(|_| "0.0.0.0:8099".into());
    let listener = tokio::net::TcpListener::bind(&address).await?;
    println!("DLRG Dülmen Beta 0.4: Rust-Dienst bereit ({address})");
    axum::serve(listener, app)
        .with_graceful_shutdown(async {
            #[cfg(unix)]
            {
                if let Ok(mut term) =
                    tokio::signal::unix::signal(tokio::signal::unix::SignalKind::terminate())
                {
                    tokio::select! { _ = tokio::signal::ctrl_c() => {}, _ = term.recv() => {} }
                }
            }
            #[cfg(not(unix))]
            {
                let _ = tokio::signal::ctrl_c().await;
            }
        })
        .await?;
    Ok(())
}
