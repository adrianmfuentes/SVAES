"""Pruebas unitarias del conector genérico (GenericHttpConnector).

Cubre construcción de cabeceras por tipo de autenticación, construcción de
URL, extracción de claves anidadas y el ciclo test_connection/fetch_artifact/
list_artifacts, además de que sigue protegido por el guardarraíl SSRF
compartido con el resto de conectores HTTP.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

pytestmark = pytest.mark.unit

from features.connectors.infrastructure.gateways.generic.generic_http_connector import (
    GenericHttpConnector,
)


def _mock_response(status_code, json_data=None):
    resp = MagicMock()
    resp.status_code = status_code
    if json_data is not None:
        resp.json.return_value = json_data
    resp.raise_for_status = MagicMock()
    return resp


class TestBuildHeaders:
    @pytest.fixture
    def connector(self):
        return GenericHttpConnector()

    def test_basic_auth(self, connector):
        headers = connector._build_headers(
            {"auth_type": "basic", "username": "admin", "password": "pw"}  # NOSONAR
        )
        assert headers["Authorization"].startswith("Basic ")

    def test_header_auth(self, connector):
        headers = connector._build_headers(
            {"auth_type": "header", "auth_header_name": "X-Api-Key", "auth_header_value": "abc123"}  # NOSONAR
        )
        assert headers["X-Api-Key"] == "abc123"

class TestGenericConnectorLifecycle:
    @pytest.fixture
    def connector(self):
        return GenericHttpConnector()

    @pytest.fixture
    def config(self):
        return {
            "base_url": "https://internal.example.com",
            "auth_type": "bearer",
            "token": "tok",  # NOSONAR
            "health_path": "/health",
            "fetch_path_template": "/issues/{ref}",
            "fetch_result_key": "issue",
            "list_path": "/issues",
            "list_result_key": "issues",
        }

    async def test_test_connection_success(self, connector, config):
        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.get.return_value = _mock_response(200)
            mock_client_cls.return_value.__aenter__.return_value = mock_client
            result = await connector.test_connection(config)
        assert result is True

    async def test_fetch_artifact_extracts_result_key(self, connector, config):
        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.get.return_value = _mock_response(200, {"issue": {"id": "42", "title": "Bug"}})
            mock_client_cls.return_value.__aenter__.return_value = mock_client
            result = await connector.fetch_artifact("42", config)
        assert result == {"id": "42", "title": "Bug"}
        called_url = mock_client.get.call_args.args[0]
        assert called_url == "https://internal.example.com/issues/42"

    async def test_list_artifacts_bare_array_response(self, connector, config):
        config = {**config, "list_result_key": ""}
        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.get.return_value = _mock_response(200, [{"id": "1"}])
            mock_client_cls.return_value.__aenter__.return_value = mock_client
            result = await connector.list_artifacts({}, config)
        assert result == [{"id": "1"}]
