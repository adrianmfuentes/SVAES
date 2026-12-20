use actix_web::{App, http::StatusCode, test as web_test, web};
use serde_json::{Value, json};
use svaes_engine::{AppState, configure, evaluator, rules};

fn run(payload: Value) -> Value {
    let result = evaluator::evaluate(serde_json::from_value(payload).unwrap());
    serde_json::to_value(result).unwrap()
}

fn rule(id: &str, params: Value) -> Value {
    json!({"id": id, "severity": "OBLIGATORIA", "params": params})
}

fn task(id: &str, metadata: Value) -> Value {
    json!({"id": id, "artifact_type": "TAREA", "connector_instance_id": "c1", "metadata": metadata})
}

#[test]
fn fetch_error_makes_verdict_incomplete() {
    let out = run(json!({
        "artifacts": [task("T1", json!({}))],
        "rules": [rule("RV-01", json!({}))],
        "fetch_errors": [{"artifact_id": "T2", "artifact_type": "TAREA"}],
    }));
    assert_eq!(out["verdict"], "INCOMPLETA");
}

#[test]
fn mandatory_not_evaluated_makes_verdict_incomplete() {
    let mut r = rule("RV-01", json!({}));
    r["applicable"] = json!(false);
    let out = run(json!({"artifacts": [task("T1", json!({}))], "rules": [r]}));
    assert_eq!(out["verdict"], "INCOMPLETA");
    assert_eq!(
        out["rule_results"][0]["message"],
        "rule_evidence.no_connector"
    );
}

#[test]
fn failure_outranks_incomplete() {
    let out = run(json!({
        "artifacts": [],
        "rules": [rule("RV-01", json!({}))],
        "fetch_errors": [{"artifact_id": "T1", "artifact_type": "TAREA"}],
    }));
    assert_eq!(out["verdict"], "NO_VALIDA");
}

#[test]
fn no_rules_is_incomplete() {
    let out = run(json!({"artifacts": [], "rules": []}));
    assert_eq!(out["verdict"], "INCOMPLETA");
}

#[test]
fn rules_are_not_vacuously_ok_without_artifacts_of_type() {
    for id in ["RV-02", "RV-03", "RV-04", "RV-09"] {
        let doc = json!({"id": "D1", "artifact_type": "DOCUMENTO", "metadata": {}});
        let out = run(json!({"artifacts": [doc], "rules": [rule(id, json!({}))]}));
        assert_eq!(out["rule_results"][0]["status"], "NO_EVALUADA", "{id}");
    }
}

#[test]
fn rv04_task_without_estimation_fails_when_others_have_it() {
    let out = run(json!({
        "artifacts": [task("T1", json!({"effort": 3})), task("T2", json!({}))],
        "rules": [rule("RV-04", json!({}))],
    }));
    assert_eq!(out["verdict"], "NO_VALIDA");
}

#[test]
fn wrong_param_type_is_not_replaced_by_default() {
    let out = run(json!({
        "artifacts": [task("T1", json!({"status": "DONE"}))],
        "rules": [rule("RV-03", json!({"allowed_states": "OPEN"}))],
    }));
    assert_eq!(out["rule_results"][0]["status"], "NO_EVALUADA");
}

#[test]
fn connector_scoped_rule_ignores_other_connectors() {
    let mut r = rule("RV-03", json!({}));
    r["connector_instance_id"] = json!("c2");
    r["instance_id"] = json!("rule-7");
    let out = run(json!({"artifacts": [task("T1", json!({"status": "OPEN"}))], "rules": [r]}));
    assert_eq!(out["rule_results"][0]["status"], "NO_EVALUADA");
    assert_eq!(out["rule_results"][0]["instance_id"], "rule-7");
}

#[actix_web::test]
async fn http_auth_and_payload_limits() {
    let state = web::Data::new(AppState {
        api_key: "secret".into(),
    });
    let app = web_test::init_service(App::new().app_data(state).configure(configure)).await;
    let post = |key: &str, body: Vec<u8>| {
        web_test::TestRequest::post()
            .uri("/api/v1/verify")
            .insert_header(("X-Engine-Api-Key", key.to_string()))
            .insert_header(("Content-Type", "application/json"))
            .set_payload(body)
            .to_request()
    };
    let big = json!({"artifacts": [task("T1", json!({"body": "x".repeat(3 << 20)}))], "rules": []});

    let res = web_test::call_service(&app, post("wrong", b"not json".to_vec())).await;
    assert_eq!(res.status(), StatusCode::UNAUTHORIZED);
    let res = web_test::call_service(&app, post("secret", serde_json::to_vec(&big).unwrap())).await;
    assert_eq!(res.status(), StatusCode::OK);
    let bad = json!({"artifacts": [], "rules": [{"id": "RV-01", "severity": "obligatoria", "params": {}}]});
    let res = web_test::call_service(&app, post("secret", serde_json::to_vec(&bad).unwrap())).await;
    assert_eq!(res.status(), StatusCode::BAD_REQUEST);
}

/// El backend contrasta su catálogo contra este fichero (su imagen no incluye `engine/`).
#[test]
fn catalog_file_matches_registry() {
    let expected = serde_json::to_string_pretty(rules::REGISTRY).unwrap() + "\n";
    let path = concat!(env!("CARGO_MANIFEST_DIR"), "/rules.json");
    let actual = std::fs::read_to_string(path)
        .unwrap_or_default()
        .replace("\r\n", "\n");
    assert_eq!(actual, expected, "regenerar rules.json");
}
