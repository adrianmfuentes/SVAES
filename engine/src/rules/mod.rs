//! Catálogo de reglas. Añadir una regla = módulo con `evaluate` + entrada en `REGISTRY`.

use crate::models::{Artifact, RuleEvaluation, RuleStatus, VerificationRule};
use serde::Serialize;

pub mod custom_field_check;
pub mod rv01;
pub mod rv02;
pub mod rv03;
pub mod rv04;
pub mod rv05;
pub mod rv06;
pub mod rv07;
pub mod rv08;
pub mod rv09;
pub mod rv10;

/// Tipo JSON esperado para un parámetro configurable de una regla.
#[derive(Debug, Clone, Copy, Serialize, PartialEq)]
#[serde(rename_all = "snake_case")]
pub enum ParamKind {
    Text,
    TextList,
    Any,
}

pub struct RuleContext<'a> {
    pub artifacts: &'a [Artifact],
    pub rule: &'a VerificationRule,
    pub release_version: Option<&'a str>,
}

#[derive(Serialize)]
pub struct RuleSpec {
    pub id: &'static str,
    pub params: &'static [(&'static str, ParamKind)],
    /// Si la regla admite limitarse a los artefactos de un único conector.
    pub connector_scoped: bool,
    #[serde(skip)]
    pub evaluate: fn(&RuleContext) -> RuleEvaluation,
}

macro_rules! rule {
    ($id:literal, $module:ident, $scoped:literal, [$($name:literal : $kind:ident),*]) => {
        RuleSpec {
            id: $id,
            params: &[$(($name, ParamKind::$kind)),*],
            connector_scoped: $scoped,
            evaluate: |ctx| $module::evaluate(ctx.artifacts, ctx.rule),
        }
    };
}

pub static REGISTRY: &[RuleSpec] = &[
    rule!("RV-01", rv01, false, []),
    rule!("RV-02", rv02, false, ["source_type": Text, "target_type": Text, "reference_field": Text]),
    rule!("RV-03", rv03, true, ["artifact_type": Text, "allowed_states": TextList, "status_field": Text]),
    rule!("RV-04", rv04, true, ["artifact_type": Text, "numeric_fields": TextList]),
    rule!("RV-05", rv05, true, ["artifact_type": Text, "accessible_field": Text]),
    RuleSpec {
        id: "RV-06",
        params: &[
            ("artifact_type", ParamKind::Text),
            ("attribute", ParamKind::Text),
            ("expected_value", ParamKind::Text),
        ],
        connector_scoped: true,
        evaluate: |ctx| rv06::evaluate(ctx.artifacts, ctx.rule, ctx.release_version),
    },
    rule!("RV-07", rv07, false, ["artifact_type": Text, "marker_field": Text]),
    rule!("RV-08", rv08, false, ["master_type": Text, "master_artifact_id": Text, "master_field": Text, "target_type": Text]),
    rule!("RV-09", rv09, true, ["artifact_type": Text, "reference_fields": TextList, "accessible_field": Text]),
    rule!("RV-10", rv10, true, ["artifact_type": Text, "status_field": Text, "approved_states": TextList]),
    rule!("custom_field_check", custom_field_check, true, ["artifact_type": Text, "field": Text, "operator": Text, "value": Any]),
];

pub fn find(id: &str) -> Option<&'static RuleSpec> {
    REGISTRY.iter().find(|spec| spec.id == id)
}

impl RuleSpec {
    /// Primer parámetro presente con un tipo incorrecto. Sin esta comprobación la
    /// regla usaría silenciosamente el valor por defecto.
    pub fn invalid_param(&self, rule: &VerificationRule) -> Option<&'static str> {
        self.params.iter().find_map(|(name, kind)| {
            let value = rule.params.get(*name)?;
            let valid = value.is_null()
                || match kind {
                    ParamKind::Text => value.is_string(),
                    ParamKind::TextList => value
                        .as_array()
                        .is_some_and(|items| items.iter().all(|v| v.is_string())),
                    ParamKind::Any => true,
                };
            (!valid).then_some(*name)
        })
    }
}

/// Sin artefactos del tipo exigido no hay nada que dar por bueno.
pub(crate) fn no_artifacts_of_type(rule: &VerificationRule, artifact_type: &str) -> RuleEvaluation {
    not_evaluated(
        rule,
        "rule_evidence.no_evaluada.no_artifacts_of_type",
        Some(serde_json::json!({ "artifact_type": artifact_type })),
    )
}

/// Resultado NO_EVALUADA con su clave de evidencia.
pub(crate) fn not_evaluated(
    rule: &VerificationRule,
    message: &str,
    params: Option<serde_json::Value>,
) -> RuleEvaluation {
    RuleEvaluation {
        rule_id: rule.id.clone(),
        status: RuleStatus::NoEvaluada,
        message: Some(message.to_string()),
        message_params: params,
    }
}
