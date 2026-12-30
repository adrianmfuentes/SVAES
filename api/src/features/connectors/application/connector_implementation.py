from features.connectors.application.ports.i_connector_registry import IConnectorRegistry
from shared.domain.exceptions import ValidationError


def resolve_implementation(registry: IConnectorRegistry, implementation: str):
    """Implementación registrada para un conector, o error de validación."""
    try:
        return registry.get_by_implementation(implementation)
    except KeyError:
        raise ValidationError(f"Implementación '{implementation}' no soportada")
