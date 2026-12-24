"""Agrupa los casos de uso de una capacidad bajo un mismo objeto para los tests.

Cada atributo es el `execute` del caso de uso real, así que las aserciones ejercitan
el código de `features/*/application/<capacidad>/<intención>.py`.
"""
import importlib
import inspect
from types import SimpleNamespace

# grupo -> (feature, {operación: "capacidad.modulo:Clase"})
_CATALOG: dict[str, tuple[str, dict[str, str]]] = {
    "organization": ("organizations", {
        "create_organization": "lifecycle.provision_organization:ProvisionOrganization",
        "get_organization": "directory.get_organization:GetOrganization",
        "list_organizations": "directory.list_organizations:ListOrganizations",
        "restore_organization": "lifecycle.restore_organization:RestoreOrganization",
        "delete_organization": "lifecycle.delete_organization:DeleteOrganization",
        "transfer_ownership": "ownership.transfer_ownership:TransferOwnership",
    }),
}


def _load(feature: str, target: str) -> type:
    module, cls = target.split(":")
    return getattr(importlib.import_module(f"features.{feature}.application.{module}"), cls)


def _facade(group: str, parameters: tuple[str, ...]):
    """Factoría con los mismos argumentos que necesitan los casos de uso del grupo."""
    def build(*args, **kwargs):
        dependencies = dict(zip(parameters, args), **kwargs)
        facade = SimpleNamespace(**{f"_{name}": value for name, value in dependencies.items()})
        feature, operations = _CATALOG[group]
        for operation, target in operations.items():
            use_case = _load(feature, target)
            accepted = inspect.signature(use_case).parameters
            instance = use_case(**{k: v for k, v in dependencies.items() if k in accepted})
            setattr(facade, operation, instance.execute)
        return facade

    return build


def override_use_cases(app, group: str, factory) -> None:
    """Sustituye los providers del grupo: cada caso de uso delega en `factory().<operación>`."""
    feature, operations = _CATALOG[group]
    providers = importlib.import_module(f"features.{feature}.infrastructure.api.providers")
    for operation, target in operations.items():
        intent = target.split(":")[0].split(".")[1]
        provider = getattr(providers, f"provide_{intent}", None)
        if provider is not None:
            app.dependency_overrides[provider] = (
                lambda name=operation: SimpleNamespace(execute=getattr(factory(), name))
            )


organization_use_cases = _facade(
    "organization", ("organization_repository", "members"),
)
