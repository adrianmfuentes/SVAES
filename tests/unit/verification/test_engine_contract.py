"""Contrato con el motor y protecciones añadidas en la auditoría."""
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from features.verification.domain.rule_names import RULE_CONNECTOR_TYPES, RULE_NAMES
from shared.domain.exceptions import ConnectorConnectionFailedError
from shared.infrastructure.outbound_url import assert_safe_outbound_url

CATALOG = Path(__file__).resolve().parents[3] / "engine" / "rules.json"


def test_backend_rule_catalog_matches_engine():
    engine_ids = {rule["id"] for rule in json.loads(CATALOG.read_text(encoding="utf-8"))}
    assert engine_ids == set(RULE_NAMES)
    assert set(RULE_CONNECTOR_TYPES) <= engine_ids


@pytest.mark.parametrize("address", ["172.18.0.5", "127.0.0.1", "::1"])
def test_hostname_resolving_to_private_address_is_blocked(address):
    with patch("socket.getaddrinfo", return_value=[(0, 0, 0, "", (address, 0))]):
        with pytest.raises(ConnectorConnectionFailedError):
            assert_safe_outbound_url("http://postgres:5432/")


def test_public_hostname_is_allowed():
    with patch("socket.getaddrinfo", return_value=[(0, 0, 0, "", ("93.184.215.14", 0))]):
        assert_safe_outbound_url("https://example.com/api")
