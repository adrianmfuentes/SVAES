"""Composición: todo lo que publica `bootstrap` se construye y coincide con lo que piden los routers."""
import inspect
from typing import Annotated, get_args, get_origin

from fastapi.params import Depends

# Casos de uso que consume un adaptador de `bootstrap` y no un router.
_WITHOUT_ENDPOINT = {"verify_artifact_ref"}


def _is_use_case(instance) -> bool:
    return type(instance).__module__.startswith("features.") and ".application." in type(instance).__module__


def _leaf_routes(routes):
    """FastAPI no aplana `include_router`: los agregadores guardan el router original."""
    for route in routes:
        included = getattr(route, "original_router", None)
        if included is None:
            yield route
        else:
            yield from _leaf_routes(included.routes)


def _endpoint_dependencies(routes):
    for route in _leaf_routes(routes):
        endpoint = getattr(route, "endpoint", None)
        if endpoint is None:
            continue
        for parameter in inspect.signature(endpoint).parameters.values():
            if get_origin(parameter.annotation) is Annotated:
                expected, *metadata = get_args(parameter.annotation)
            else:
                expected, metadata = parameter.annotation, [parameter.default]
            for item in metadata:
                if isinstance(item, Depends):
                    yield endpoint.__name__, expected, item.dependency


def _router_modules():
    from bootstrap import routers

    return [getattr(routers, name) for name in routers.__all__]


def test_every_published_factory_builds():
    from bootstrap import wiring
    from bootstrap.containers.verification import build_run_verification
    from bootstrap.workers.scheduler_worker import _build_launch_verification

    for name, factory in wiring._FACTORIES.items():
        if name != "jwt_handler":
            assert factory() is not None, name
    assert build_run_verification() is not None
    assert _build_launch_verification() is not None


def test_every_endpoint_receives_the_use_case_it_declares():
    from bootstrap import wiring

    checked = set()
    for router in _router_modules():
        for endpoint, expected, dependency in _endpoint_dependencies(router.routes):
            prefix, _, name = getattr(dependency, "__name__", "").partition("_")
            if prefix != "provide":
                continue
            assert name in wiring._FACTORIES, f"{endpoint}: falta '{name}' en bootstrap.wiring"
            assert isinstance(wiring._FACTORIES[name](), expected), f"{endpoint}: '{name}' no es {expected.__name__}"
            checked.add(name)

    intentions = {n for n, factory in wiring._FACTORIES.items() if n != "jwt_handler" and _is_use_case(factory())}
    assert intentions - checked == _WITHOUT_ENDPOINT
