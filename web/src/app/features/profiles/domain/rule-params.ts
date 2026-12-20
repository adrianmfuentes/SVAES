import { ProfileRule } from '../services/profile.service';

export const RULE_CONNECTOR_TYPES_FRONTEND: Record<string, string[]> = {
  'RV-01': [],
  'RV-02': ['GESTOR_TAREAS', 'REPO_CODIGO'],
  'RV-03': ['GESTOR_TAREAS'],
  'RV-04': ['GESTOR_TAREAS'],
  'RV-05': ['SISTEMA_DOCUMENTAL'],
  'RV-06': ['SISTEMA_DOCUMENTAL'],
  'RV-07': ['GESTOR_TAREAS', 'GESTION_CAMBIOS', 'HERRAMIENTA_PLANIFICACION'],
  'RV-08': ['GESTOR_TAREAS', 'HERRAMIENTA_PLANIFICACION'],
  'RV-09': ['REPO_CODIGO'],
  'RV-10': ['SISTEMA_DOCUMENTAL'],
};

export const RULE_DEFAULT_ARTIFACT_TYPES_FRONTEND: Record<string, string> = {
  'RV-03': 'TAREA',
  'RV-04': 'TAREA',
  'RV-05': 'DOCUMENTO',
  'RV-06': 'DOCUMENTO',
  'RV-09': 'CODIGO',
  'RV-10': 'DOCUMENTO',
  'RV-08': 'TAREA',
  custom_field_check: 'TAREA',
};

export const CUSTOM_FIELD_CHECK_OPERATORS = [
  'non_empty',
  'equals',
  'not_equals',
  'contains',
  'gt',
  'gte',
  'lt',
  'lte',
] as const;

export const ARTIFACT_TYPES = ['TAREA', 'CODIGO', 'DOCUMENTO', 'PLAN', 'CAMBIO'];

/** "80" -> 80 (number), but "007"/"1e10"/"v2" stay strings: a round-trip check
 * (String(Number(x)) === x) tells apart a plain integer/decimal from an
 * identifier that merely looks numeric. Mirrors what the API stores in
 * `VerificationRule.params.value`, which the Rust engine reads back as a
 * typed JSON value (see engine/src/rules/custom_field_check.rs).
 */
export function coerceCustomFieldValue(raw: string): string | number {
  const trimmed = raw.trim();
  const asNumber = Number(trimmed);
  const looksNumeric =
    trimmed.length > 0 && !Number.isNaN(asNumber) && String(asNumber) === trimmed;
  return looksNumeric ? asNumber : raw;
}

/** Client-side mirror of `custom_field_check::field_matches` in the Rust engine,
 * for the live preview only — never used to decide a real verdict. Keeping the
 * two in sync is why every branch here is commented with its Rust counterpart.
 */
export function isNonEmptyValue(value: unknown): boolean {
  if (value === undefined || value === null) return false;
  if (typeof value === 'string') return value.trim().length > 0;
  if (Array.isArray(value)) return value.length > 0;
  if (typeof value === 'object') return Object.keys(value as object).length > 0;
  return true;
}

export function customFieldMatches(
  actual: unknown,
  operator: string,
  expected: string | number | undefined,
): boolean {
  if (operator === 'non_empty') return isNonEmptyValue(actual);
  if (actual === undefined || actual === null) return false;
  switch (operator) {
    case 'equals':
      return actual === expected;
    case 'not_equals':
      return actual !== expected;
    case 'contains':
      return (
        typeof actual === 'string' && typeof expected === 'string' && actual.includes(expected)
      );
    case 'gt':
    case 'gte':
    case 'lt':
    case 'lte': {
      const a = typeof actual === 'number' ? actual : Number.NaN;
      const e = typeof expected === 'number' ? expected : Number.NaN;
      if (Number.isNaN(a) || Number.isNaN(e)) return false;
      const comparisons: Record<string, boolean> = {
        gt: a > e,
        gte: a >= e,
        lt: a < e,
        lte: a <= e,
      };
      return comparisons[operator];
    }
    default:
      return false;
  }
}

export function ruleSupportsArtifactType(template: string): boolean {
  return template in RULE_DEFAULT_ARTIFACT_TYPES_FRONTEND;
}

export function defaultArtifactType(template: string): string {
  return RULE_DEFAULT_ARTIFACT_TYPES_FRONTEND[template] ?? 'TAREA';
}

export interface RuleFormValue {
  artifactType?: string | null;
  expectedValue?: string | null;
  approvedStates?: string | null;
  masterArtifactId?: string | null;
  masterField?: string | null;
  customField?: string | null;
  customOperator?: string | null;
  customValue?: string | null;
}

/** `params` of a verification rule, as the API stores them, from the rule form. */
export function buildRuleParams(template: string, form: RuleFormValue): Record<string, unknown> {
  const params: Record<string, unknown> = {};
  if (form.artifactType && ruleSupportsArtifactType(template)) {
    params['artifact_type'] = form.artifactType;
  }
  if (template === 'RV-06' && form.expectedValue) {
    params['expected_value'] = form.expectedValue;
  }
  if (template === 'RV-10' && form.approvedStates) {
    params['approved_states'] = form.approvedStates
      .split(',')
      .map((s) => s.trim())
      .filter((s) => s.length > 0);
  }
  if (template === 'RV-08') {
    if (form.masterArtifactId) params['master_artifact_id'] = form.masterArtifactId.trim();
    if (form.masterField) params['master_field'] = form.masterField.trim();
  }
  if (template === 'custom_field_check') {
    if (form.customField) params['field'] = form.customField.trim();
    params['operator'] = form.customOperator || 'non_empty';
    if (form.customOperator !== 'non_empty' && form.customValue) {
      params['value'] = coerceCustomFieldValue(form.customValue);
    }
  }
  return params;
}

/** Inverse of `buildRuleParams`: what the form shows when editing a rule. */
export function ruleToFormValue(rule: ProfileRule) {
  const params = rule.params as Record<string, any> | undefined;
  const approvedStates = params?.['approved_states'];
  return {
    rule_template: rule.rule_template,
    severity: rule.severity,
    artifactType: params?.['artifact_type'] ?? '',
    expectedValue: params?.['expected_value'] ?? '',
    approvedStates: Array.isArray(approvedStates) ? approvedStates.join(',') : '',
    masterArtifactId: params?.['master_artifact_id'] ?? '',
    masterField: params?.['master_field'] ?? '',
    customField: params?.['field'] ?? '',
    customOperator: params?.['operator'] ?? 'non_empty',
    customValue: params?.['value'] !== undefined ? String(params['value']) : '',
  };
}

export interface CustomPreview {
  status: 'ok' | 'fail' | 'error' | 'no_data';
  /** Translation key (or, once translated by the component, the text). */
  message: string;
}

/** Live preview of a custom field rule against a sample JSON artifact. */
export function previewCustomRule(
  field: string,
  operator: string,
  rawValue: string,
  sampleJson: string,
): CustomPreview {
  const name = field.trim();
  if (!name) return { status: 'no_data', message: 'profiles.custom_preview_no_field' };

  let sample: Record<string, unknown>;
  try {
    const parsed = JSON.parse(sampleJson);
    if (typeof parsed !== 'object' || parsed === null || Array.isArray(parsed)) {
      throw new Error('not an object');
    }
    sample = parsed as Record<string, unknown>;
  } catch {
    return { status: 'error', message: 'profiles.custom_preview_invalid_json' };
  }

  const expected =
    operator === 'non_empty' || !rawValue ? undefined : coerceCustomFieldValue(rawValue);
  const passed = customFieldMatches(sample[name], operator, expected);
  return {
    status: passed ? 'ok' : 'fail',
    message: passed ? 'profiles.custom_preview_pass' : 'profiles.custom_preview_fail',
  };
}
