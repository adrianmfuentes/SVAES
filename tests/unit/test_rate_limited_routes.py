"""Los endpoints públicos o que aceptan secretos llevan límite de peticiones."""
import pytest
from fastapi.routing import iter_route_contexts

from bootstrap.application import create_app
from shared.infrastructure.rate_limit import api_key_limiter, limiter

PROTECTED = [
    "authentication.reset_password",
    "authentication.activate_account",
    "authentication.enable_2fa",
    "authentication.disable_2fa",
    "access_requests.create_access_request",
    "feedback.submit_feedback",
]


@pytest.mark.parametrize("endpoint", PROTECTED)
def test_endpoint_is_rate_limited(endpoint):
    create_app()
    assert any(name.endswith(endpoint) for name in limiter._route_limits), endpoint


def test_every_ci_route_is_rate_limited():
    ci = [
        route.endpoint for route in iter_route_contexts(create_app().routes)
        if (getattr(route, "openapi_extra", None) or {}).get("x-api-key")
    ]
    assert ci
    limited = api_key_limiter._route_limits
    assert not [f.__name__ for f in ci if f"{f.__module__}.{f.__name__}" not in limited]
