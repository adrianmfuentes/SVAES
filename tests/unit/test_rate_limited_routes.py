"""Los endpoints públicos o que aceptan secretos llevan límite de peticiones."""
import pytest

from bootstrap.application import create_app
from shared.infrastructure.rate_limit import limiter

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
