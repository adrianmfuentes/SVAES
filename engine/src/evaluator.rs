use crate::aggregator::aggregate;
use crate::models::{
    Artifact, EngineResult, RuleEvaluation, RuleResult, RuleStatus, Severity, SummaryData,
    VerificationPayload, VerificationRule,
};
use crate::rules::{self, RuleContext, not_evaluated};

/// Evalúa todas las reglas del perfil y calcula el veredicto global.
pub fn evaluate(payload: VerificationPayload) -> EngineResult {
    let evaluations: Vec<RuleEvaluation> = payload
        .rules
        .iter()
        .map(|rule| evaluate_rule(rule, &payload))
        .collect();

    let verdict = aggregate(
        &evaluations,
        &payload.rules,
        !payload.fetch_errors.is_empty(),
    );
    let summary = summarize(&evaluations);
    let rule_results = evaluations
        .into_iter()
        .zip(&payload.rules)
        .map(|(evaluation, rule)| RuleResult {
            instance_id: rule.instance_id.clone(),
            evaluation,
        })
        .collect();

    EngineResult {
        verdict,
        rule_results,
        summary,
    }
}

fn evaluate_rule(rule: &VerificationRule, payload: &VerificationPayload) -> RuleEvaluation {
    if rule.severity == Severity::Excluida {
        return not_evaluated(rule, "rule_evidence.no_evaluada.excluded", None);
    }
    let Some(spec) = rules::find(&rule.id) else {
        return not_evaluated(rule, "rule_evidence.no_evaluada.unknown_rule", None);
    };
    if !rule.applicable {
        return not_evaluated(rule, "rule_evidence.no_connector", None);
    }
    if let Some(param) = spec.invalid_param(rule) {
        return not_evaluated(
            rule,
            "rule_evidence.no_evaluada.invalid_param",
            Some(serde_json::json!({ "param": param })),
        );
    }

    let scoped: Vec<Artifact>;
    let artifacts = match &rule.connector_instance_id {
        Some(connector) if spec.connector_scoped => {
            scoped = payload
                .artifacts
                .iter()
                .filter(|a| a.connector_instance_id.as_ref() == Some(connector))
                .cloned()
                .collect();
            &scoped[..]
        }
        _ => &payload.artifacts[..],
    };

    (spec.evaluate)(&RuleContext {
        artifacts,
        rule,
        release_version: payload.release_version.as_deref(),
    })
}

fn summarize(results: &[RuleEvaluation]) -> SummaryData {
    let count = |status: RuleStatus| results.iter().filter(|r| r.status == status).count();
    SummaryData {
        total: results.len(),
        ok: count(RuleStatus::Ok),
        error: count(RuleStatus::Error),
        warning: count(RuleStatus::Warning),
        not_evaluated: count(RuleStatus::NoEvaluada),
    }
}
