import { buildRuleParams, previewCustomRule, ruleToFormValue } from './rule-params';

describe('rule params', () => {
  it('should only send the artifact type for templates that support it', () => {
    expect(buildRuleParams('RV-03', { artifactType: 'TAREA' })).toEqual({ artifact_type: 'TAREA' });
    expect(buildRuleParams('RV-01', { artifactType: 'TAREA' })).toEqual({});
  });

  it('should split the approved states of RV-10', () => {
    expect(buildRuleParams('RV-10', { approvedStates: ' ok , ,done ' })).toEqual({
      approved_states: ['ok', 'done'],
    });
  });

  it('should keep identifiers as text and plain numbers as numbers', () => {
    const form = { customField: ' points ', customOperator: 'gt' };
    expect(buildRuleParams('custom_field_check', { ...form, customValue: '80' })).toEqual({
      field: 'points',
      operator: 'gt',
      value: 80,
    });
    expect(buildRuleParams('custom_field_check', { ...form, customValue: '007' })['value']).toBe(
      '007',
    );
  });

  it('should restore the form from a stored rule', () => {
    const value = ruleToFormValue({
      rule_template: 'RV-10',
      severity: 'HIGH',
      params: { approved_states: ['a', 'b'] },
    } as any);
    expect(value.approvedStates).toBe('a,b');
    expect(value.customOperator).toBe('non_empty');
  });

  it('should preview a custom rule against a sample', () => {
    expect(previewCustomRule('', 'non_empty', '', '{}').status).toBe('no_data');
    expect(previewCustomRule('a', 'gt', '1', 'nope').status).toBe('error');
    expect(previewCustomRule('a', 'gt', '1', '{"a": 2}').status).toBe('ok');
    expect(previewCustomRule('a', 'gt', '3', '{"a": 2}').status).toBe('fail');
  });
});
