use crate::models::{Artifact, RuleEvaluation, RuleStatus, VerificationRule};
use serde_json::json;

/// RV-02: Implementa una búsqueda cruzada para verificar trazabilidad.
///
/// # Parámetros
/// * `artifacts` - Slice de artefactos a verificar.
/// * `rule_config` - Configuración de la regla con parámetros opcionales:
///   - `source_type`: Tipo de artefacto fuente que contiene referencias (default: "CODIGO").
///   - `target_type`: Tipo de artefacto destino que debe existir (default: "TAREA").
///   - `reference_field`: Campo de metadata que contiene el ID referenciado (default: "task_id").
///
/// # Lógica
/// 1. Filtra artefactos por tipo fuente (default: "CODIGO").
/// 2. Por cada artefacto fuente, extrae el campo de referencia de su metadata.
/// 3. Busca si existe algún artefacto del tipo destino (default: "TAREA") con ese ID.
/// 4. Si no existe, retorna Error con los IDs huérfanos.
/// 5. Si todos existen, retorna Ok.
///
/// # Retorno
/// `RuleEvaluation` con el estado correspondiente y mensaje detallado si hay referencias faltantes.
pub fn evaluate(artifacts: &[Artifact], rule_config: &VerificationRule) -> RuleEvaluation {
    if artifacts.is_empty() {
        return RuleEvaluation {
            rule_id: rule_config.id.clone(),
            status: RuleStatus::NoEvaluada,
            message: Some("rule_evidence.no_evaluada.empty_artifacts".to_string()),
            message_params: None,
        };
    }

    let source_type = rule_config
        .params
        .get("source_type")
        .and_then(|v| v.as_str())
        .unwrap_or("CODIGO");

    let target_type = rule_config
        .params
        .get("target_type")
        .and_then(|v| v.as_str())
        .unwrap_or("TAREA");

    let reference_field = rule_config
        .params
        .get("reference_field")
        .and_then(|v| v.as_str())
        .unwrap_or("task_id");

    let source_ids: std::collections::HashSet<&str> = artifacts
        .iter()
        .filter(|a| a.artifact_type == target_type)
        .map(|a| a.id.as_str())
        .collect();

    let sources: Vec<&Artifact> = artifacts
        .iter()
        .filter(|a| a.artifact_type == source_type)
        .collect();
    if sources.is_empty() {
        return crate::rules::no_artifacts_of_type(rule_config, source_type);
    }
    let reference_of = |a: &'_ Artifact| {
        a.metadata
            .get(reference_field)
            .and_then(|v| v.as_str())
            .filter(|v| !v.is_empty())
            .map(str::to_owned)
    };
    if sources.iter().all(|a| reference_of(a).is_none()) {
        return crate::rules::not_evaluated(
            rule_config,
            "rule_evidence.no_evaluada.missing_field",
            Some(json!({ "field": reference_field })),
        );
    }

    let mut missing_references: Vec<String> = Vec::new();

    for artifact in &sources {
        match reference_of(artifact) {
            Some(reference) if source_ids.contains(reference.as_str()) => {}
            Some(reference) => missing_references.push(reference),
            None => missing_references.push(format!("{} (-)", artifact.id)),
        }
    }

    if missing_references.is_empty() {
        RuleEvaluation {
            rule_id: rule_config.id.clone(),
            status: RuleStatus::Ok,
            message: None,
            message_params: None,
        }
    } else {
        RuleEvaluation {
            rule_id: rule_config.id.clone(),
            status: RuleStatus::Error,
            message: Some("rule_evidence.error.RV-02".to_string()),
            message_params: Some(json!({
                "count": missing_references.len().to_string(),
                "source_type": source_type,
                "target_type": target_type,
                "missing_refs": format!("{:?}", missing_references),
            })),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::models::Severity;
    use serde_json::json;

    fn make_artifact(id: &str, artifact_type: &str, metadata: serde_json::Value) -> Artifact {
        Artifact {
            id: id.to_string(),
            artifact_type: artifact_type.to_string(),
            metadata,
            ..Default::default()
        }
    }

    fn make_rule(id: &str) -> VerificationRule {
        VerificationRule {
            id: id.to_string(),
            severity: Severity::Obligatoria,
            params: json!({}),
            ..Default::default()
        }
    }

    /// TC-UNI-MOT-02: RV-02 caso base — todas las referencias existen.
    /// Each Choice: cubre el resultado OK para trazabilidad entre artefactos.
    #[test]
    fn tc_uni_mot_02_rv02_all_references_exist_returns_ok() {
        let artifacts = vec![
            make_artifact("T-001", "TAREA", json!({})),
            make_artifact("T-002", "TAREA", json!({})),
            make_artifact("C-001", "CODIGO", json!({"task_id": "T-001"})),
            make_artifact("C-002", "CODIGO", json!({"task_id": "T-002"})),
        ];
        let rule = make_rule("RV-02");

        let result = evaluate(&artifacts, &rule);

        assert_eq!(result.status, RuleStatus::Ok);
        assert!(result.message.is_none());
    }

    /// TC-UNI-MOT-12: RV-02 — referencia huérfana produce ERROR.
    /// Each Choice: cubre el resultado ERROR para el catálogo de trazabilidad.
    #[test]
    fn tc_uni_mot_12_rv02_orphan_reference_returns_error() {
        let artifacts = vec![
            make_artifact("T-001", "TAREA", json!({})),
            make_artifact("C-001", "CODIGO", json!({"task_id": "T-001"})),
            make_artifact("C-002", "CODIGO", json!({"task_id": "T-999"})),
        ];
        let rule = make_rule("RV-02");

        let result = evaluate(&artifacts, &rule);

        assert_eq!(result.status, RuleStatus::Error);
        let msg = result.message.unwrap();
        assert_eq!(msg, "rule_evidence.error.RV-02");
        let params = result.message_params.unwrap();
        assert!(params["missing_refs"].as_str().unwrap().contains("T-999"));
    }

    #[test]
    fn codigo_without_task_id_field_is_not_evaluated() {
        // CODIGO artifacts without the reference field are silently skipped (field is optional).
        let artifacts = vec![
            make_artifact("T-001", "TAREA", json!({})),
            make_artifact("C-001", "CODIGO", json!({})),
        ];
        let result = evaluate(&artifacts, &make_rule("RV-02"));
        assert_eq!(result.status, RuleStatus::NoEvaluada);
    }

    #[test]
    fn no_codigo_artifacts_returns_no_evaluada() {
        let artifacts = vec![make_artifact("T-001", "TAREA", json!({}))];
        let result = evaluate(&artifacts, &make_rule("RV-02"));
        assert_eq!(result.status, RuleStatus::NoEvaluada);
    }

    #[test]
    fn empty_artifacts_returns_no_evaluada() {
        let artifacts: Vec<Artifact> = vec![];
        let result = evaluate(&artifacts, &make_rule("RV-02"));
        assert_eq!(result.status, RuleStatus::NoEvaluada);
    }
}
