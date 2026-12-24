from features.verification.domain.rule_names import CUSTOM_FIELD_CHECK_OPERATORS
from shared.domain.exceptions import ValidationError


def validate_rule_params(rule_template: str, params: dict) -> None:
    """Valida la forma de `params` para plantillas de regla que lo requieren.

    `rule_template`/`params` son texto libre a propósito (ver core/rule_names.py)
    para no acoplar el catálogo de reglas del motor Rust al backend, pero
    `custom_field_check` sí tiene una forma de params conocida y merece
    validarse aquí para no descubrir un error de tipeo solo tras lanzar
    la verificación y ver "NO_EVALUADA" en el motor.
    """
    if rule_template != "custom_field_check":
        return
    field = params.get("field")
    if not isinstance(field, str) or not field.strip():
        raise ValidationError("La regla personalizada requiere un 'field' no vacío.")
    artifact_type = params.get("artifact_type")
    if not isinstance(artifact_type, str) or not artifact_type.strip():
        raise ValidationError("La regla personalizada requiere un 'artifact_type' no vacío.")
    operator = params.get("operator", "non_empty")
    if operator not in CUSTOM_FIELD_CHECK_OPERATORS:
        raise ValidationError(
            f"Operador de regla personalizada no soportado: '{operator}'. "
            f"Valores permitidos: {', '.join(sorted(CUSTOM_FIELD_CHECK_OPERATORS))}."
        )
    if operator != "non_empty" and "value" not in params:
        raise ValidationError(f"El operador '{operator}' requiere un 'value' de comparación.")
