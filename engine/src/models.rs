//! Contrato entre el backend y el motor de verificación.

use serde::{Deserialize, Serialize};
use serde_json::Value;

#[derive(Debug, Serialize, Deserialize, Clone, Default)]
pub struct Artifact {
    pub id: String,
    pub artifact_type: String,
    #[serde(default)]
    pub connector_instance_id: Option<String>,
    pub metadata: Value,
}

#[derive(Debug, Serialize, Deserialize, Clone, Copy, PartialEq, Eq, Default)]
#[serde(rename_all = "UPPERCASE")]
pub enum Severity {
    #[default]
    Obligatoria,
    Opcional,
    Excluida,
}

#[derive(Debug, Deserialize, Clone)]
pub struct VerificationRule {
    /// Identificador de la instancia dentro del perfil; se devuelve en el resultado.
    #[serde(default)]
    pub instance_id: Option<String>,
    /// Plantilla del catálogo (RV-01, custom_field_check...).
    pub id: String,
    pub severity: Severity,
    pub params: Value,
    /// Conector al que se limita la regla (solo reglas de un único tipo de conector).
    #[serde(default)]
    pub connector_instance_id: Option<String>,
    /// `false` si el backend sabe que no hay ningún conector que alimente la regla.
    #[serde(default = "default_true")]
    pub applicable: bool,
}

fn default_true() -> bool {
    true
}

impl Default for VerificationRule {
    fn default() -> Self {
        Self {
            instance_id: None,
            id: String::new(),
            severity: Severity::default(),
            params: Value::Null,
            connector_instance_id: None,
            applicable: true,
        }
    }
}

/// Artefacto que el backend no pudo recuperar de su conector.
#[derive(Debug, Deserialize, Clone)]
pub struct FetchError {
    pub artifact_id: String,
    pub artifact_type: String,
}

#[derive(Debug, Deserialize)]
pub struct VerificationPayload {
    pub artifacts: Vec<Artifact>,
    pub rules: Vec<VerificationRule>,
    #[serde(default)]
    pub fetch_errors: Vec<FetchError>,
    /// Versión de la entrega en verificación; la usa RV-06 sin `expected_value`.
    #[serde(default)]
    pub release_version: Option<String>,
}

#[derive(Debug, Serialize, Deserialize, PartialEq)]
#[serde(rename_all = "SCREAMING_SNAKE_CASE")]
pub enum RuleStatus {
    Ok,
    Error,
    Warning,
    NoEvaluada,
}

#[derive(Debug, Serialize, Deserialize)]
pub struct RuleEvaluation {
    pub rule_id: String,
    pub status: RuleStatus,
    pub message: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub message_params: Option<serde_json::Value>,
}

/// Resultado de una regla tal y como sale del motor, con su instancia.
#[derive(Debug, Serialize)]
pub struct RuleResult {
    #[serde(skip_serializing_if = "Option::is_none")]
    pub instance_id: Option<String>,
    #[serde(flatten)]
    pub evaluation: RuleEvaluation,
}

#[derive(Debug, Serialize, Deserialize, PartialEq, Clone, Copy)]
#[serde(rename_all = "SCREAMING_SNAKE_CASE")]
pub enum Verdict {
    Valida,
    ConAdvertencias,
    NoValida,
    /// No se puede afirmar ni negar: falta evidencia obligatoria.
    Incompleta,
}

#[derive(Debug, Serialize, Deserialize)]
#[serde(rename_all = "UPPERCASE")]
pub struct SummaryData {
    pub total: usize,
    pub ok: usize,
    pub error: usize,
    pub warning: usize,
    pub not_evaluated: usize,
}

#[derive(Debug, Serialize)]
pub struct EngineResult {
    pub verdict: Verdict,
    pub rule_results: Vec<RuleResult>,
    pub summary: SummaryData,
}
