"""
Pruebas Unitarias de Conectores (consolidated)
Combines connector tests from:
- test_connectors_optimized.py  (GitLab/Jira credentials, network, timeout)
- test_low_coverage_boost.py    (Redmine, JiraSM, Trello, Linear, WikiJS, Plane, Gitea, Confluence, ClickUp)
- test_more_services.py         (ConnectorRegistry, BaseHttpConnector, ConnectorImplementations)
"""

import pytest
import httpx
from unittest.mock import AsyncMock, MagicMock, patch

pytestmark = pytest.mark.unit

GITLAB_HEALTH_URL = "https://gitlab.com/api/v4/user"
JIRA_HEALTH_URL = "https://api.atlassian.com/rest/api/3/myself"


# ── module-level fixtures ───────────────────────────────────────────────────────

@pytest.fixture
def gitlab_connector():
    from features.connectors.infrastructure.gateways.source_control.gitlab_connector import (
        GitLabConnector,
    )
    return GitLabConnector()


@pytest.fixture
def jira_connector():
    from features.connectors.infrastructure.gateways.task_management.jira_connector import (
        JiraConnector,
    )
    return JiraConnector()


# ── helpers ─────────────────────────────────────────────────────────────────────

def _mock_response(status_code, json_data=None):
    resp = MagicMock()
    resp.status_code = status_code
    if json_data is not None:
        resp.json.return_value = json_data
    resp.raise_for_status = MagicMock()
    return resp


# ═══════════════════════════════════════════════════════════════════════════════
# TestConnectorCredentials  (from test_connectors_optimized.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestConnectorCredentials:
    """TC-UNI-CON-01 y TC-UNI-CON-02: CE+VL sobre credenciales."""

    async def test_tc_uni_con_01_valid_credentials_gitlab_returns_true(
        self, gitlab_connector
    ):
        """CE+VL: credenciales válidas (token correcto) -> test_connection retorna True."""
        gitlab_connector._get = AsyncMock(
            return_value=_mock_response(200, {"id": 1, "username": "test"})
        )

        result = await gitlab_connector.test_connection(
            {"token": "glpat-valid-token-12345"} # NOSONAR
        )

        assert result is True
        gitlab_connector._get.assert_called_once_with(
            GITLAB_HEALTH_URL, {"token": "glpat-valid-token-12345"} # NOSONAR
        )

    async def test_tc_uni_con_02_invalid_credentials_jira_returns_false(
        self, jira_connector
    ):
        """CE+VL: credenciales inválidas (401) -> test_connection retorna False."""
        jira_connector._get = AsyncMock(
            return_value=_mock_response(401, {"error": "Unauthorized"})
        )

        result = await jira_connector.test_connection(
            {"email": "bad@test.com", "api_token": "wrong-token"}
        )

        assert result is False


# ═══════════════════════════════════════════════════════════════════════════════
# TestConnectorNetwork  (from test_connectors_optimized.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestConnectorNetwork:
    """TC-UNI-CON-03 y TC-UNI-CON-04: CE+VL sobre disponibilidad de red."""

    async def test_tc_uni_con_03_network_accessible_gitlab_returns_200(
        self, gitlab_connector
    ):
        """CE+VL: red accesible, endpoint health retorna 200 -> conexión OK."""
        gitlab_connector._get = AsyncMock(
            return_value=_mock_response(200, {"id": 42})
        )

        result = await gitlab_connector.test_connection(
            {"token": "glpat-network-ok"} # NOSONAR
        )

        assert result is True

    async def test_tc_uni_con_04_network_unreachable_jira_raises_connect_error(
        self, jira_connector
    ):
        """CE+VL: red inaccesible -> httpx.ConnectError al intentar health check."""
        jira_connector._get = AsyncMock(
            side_effect=httpx.ConnectError("Connection refused")
        )

        with pytest.raises(httpx.ConnectError, match="Connection refused"):
            await jira_connector.test_connection(
                {"email": "user@test.com", "api_token": "token-123"}
            )


# ═══════════════════════════════════════════════════════════════════════════════
# TestConnectorTimeoutBoundary  (from test_connectors_optimized.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestConnectorTimeoutBoundary:
    """TC-UNI-CON-05 y TC-UNI-CON-06: CE+VL sobre valores límite de timeout."""

    async def test_tc_uni_con_05_timeout_boundary_ok_gitlab(
        self, gitlab_connector
    ):
        """CE+VL: timeout límite (30s), el servidor responde antes del corte -> OK."""
        gitlab_connector._get = AsyncMock(
            return_value=_mock_response(200, {"id": 1})
        )

        result = await gitlab_connector.test_connection(
            {"token": "glpat-timeout-ok"} # NOSONAR
        )

        assert result is True

    async def test_tc_uni_con_06_timeout_exceeded_jira_raises_timeout(
        self, jira_connector
    ):
        """CE+VL: timeout excedido -> httpx.TimeoutException al contactar Jira."""
        jira_connector._get = AsyncMock(
            side_effect=httpx.TimeoutException("Request timed out")
        )

        with pytest.raises(httpx.TimeoutException, match="timed out"):
            await jira_connector.test_connection(
                {"email": "user@test.com", "api_token": "token-456"}
            )


# ═══════════════════════════════════════════════════════════════════════════════
# TestRedmineConnector  (from test_low_coverage_boost.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestRedmineConnector:
    @pytest.fixture
    def conn(self):
        from features.connectors.infrastructure.gateways.change_management.redmine_connector import RedmineConnector
        return RedmineConnector()

    @pytest.mark.asyncio
    async def test_test_connection_success(self, conn):
        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = MagicMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=None)
            mock_client.get = AsyncMock(return_value=_mock_response(200))
            mock_client_cls.return_value = mock_client
            result = await conn.test_connection({"api_key": "key", "base_url": "https://rm.example.com"})
            assert result is True

    @pytest.mark.asyncio
    async def test_fetch_artifact(self, conn):
        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = MagicMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=None)
            mock_client.get = AsyncMock(return_value=_mock_response(200, {"issue": {"id": 1, "subject": "Bug"}}))
            mock_client_cls.return_value = mock_client
            result = await conn.fetch_artifact("42", {"api_key": "key"})
            assert result == {"id": 1, "subject": "Bug"}

    @pytest.mark.asyncio
    async def test_list_artifacts_with_project(self, conn):
        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = MagicMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=None)
            mock_resp = _mock_response(200, {"issues": [{"id": 1}]})
            mock_client.get = AsyncMock(return_value=mock_resp)
            mock_client_cls.return_value = mock_client
            result = await conn.list_artifacts({"status_id": "open"}, {"api_key": "key", "project_id": "prj1"})
            assert result == [{"id": 1}]

# ═══════════════════════════════════════════════════════════════════════════════
# TestJiraSMConnector  (from test_low_coverage_boost.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestJiraSMConnector:
    @pytest.fixture
    def conn(self):
        from features.connectors.infrastructure.gateways.change_management.jira_sm_connector import JiraServiceManagementConnector
        return JiraServiceManagementConnector()

    @pytest.mark.asyncio
    async def test_fetch_artifact(self, conn):
        conn._get = AsyncMock(return_value=_mock_response(200, {"id": "REQ-1"}))
        result = await conn.fetch_artifact("REQ-1", {})
        assert result == {"id": "REQ-1"}

    @pytest.mark.asyncio
    async def test_list_artifacts(self, conn):
        conn._get = AsyncMock(return_value=_mock_response(200, {"values": [{"id": "1"}]}))
        result = await conn.list_artifacts({}, {})
        assert result == [{"id": "1"}]


# ═══════════════════════════════════════════════════════════════════════════════
# TestTrelloConnector  (from test_low_coverage_boost.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestTrelloConnector:
    @pytest.fixture
    def conn(self):
        from features.connectors.infrastructure.gateways.task_management.trello_connector import TrelloConnector
        return TrelloConnector()

    @pytest.mark.asyncio
    async def test_test_connection_success(self, conn):
        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = MagicMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=None)
            mock_client.get = AsyncMock(return_value=_mock_response(200))
            mock_client_cls.return_value = mock_client
            result = await conn.test_connection({"api_key": "k", "token": "t"})
            assert result is True

    @pytest.mark.asyncio
    async def test_fetch_artifact_maps_due_complete_and_closed_to_status(self, conn):
        """Trello cards have no "status" field - map dueComplete/closed to the
        flat "status" vocabulary rules like RV-03 expect."""
        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = MagicMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=None)
            mock_client_cls.return_value = mock_client

            mock_client.get = AsyncMock(return_value=_mock_response(200, {"id": "c1", "dueComplete": True}))
            result = await conn.fetch_artifact("c1", {"api_key": "k", "token": "t"})
            assert result["status"] == "completed"

            mock_client.get = AsyncMock(return_value=_mock_response(200, {"id": "c2", "closed": True}))
            result = await conn.fetch_artifact("c2", {"api_key": "k", "token": "t"})
            assert result["status"] == "archived"

    @pytest.mark.asyncio
    async def test_list_artifacts_with_board(self, conn):
        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = MagicMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=None)
            mock_client.get = AsyncMock(return_value=_mock_response(200, [{"id": "c1"}]))
            mock_client_cls.return_value = mock_client
            result = await conn.list_artifacts({}, {"api_key": "k", "token": "t", "board_id": "b1"})
            assert result == [{"id": "c1"}]

# ═══════════════════════════════════════════════════════════════════════════════
# TestLinearConnector  (from test_low_coverage_boost.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestLinearConnector:
    @pytest.fixture
    def conn(self):
        from features.connectors.infrastructure.gateways.task_management.linear_connector import LinearConnector
        return LinearConnector()

    @pytest.mark.asyncio
    async def test_fetch_artifact_flattens_state_to_status(self, conn):
        conn._post = AsyncMock(return_value=_mock_response(200, {"data": {"issue": {"id": "i1", "state": {"name": "In Progress"}}}}))
        result = await conn.fetch_artifact("i1", {"api_key": "key"})
        assert result["status"] == "In Progress"

    @pytest.mark.asyncio
    async def test_list_artifacts(self, conn):
        resp_data = {"data": {"issues": {"nodes": [{"id": "i1"}]}}}
        conn._post = AsyncMock(return_value=_mock_response(200, resp_data))
        result = await conn.list_artifacts({"first": 10}, {"api_key": "key"})
        assert result == [{"id": "i1"}]


# ═══════════════════════════════════════════════════════════════════════════════
# TestWikiJsConnector  (from test_low_coverage_boost.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestWikiJsConnector:
    @pytest.fixture
    def conn(self):
        from features.connectors.infrastructure.gateways.documentation.wikijs_connector import WikiJsConnector
        return WikiJsConnector()

    @pytest.mark.asyncio
    async def test_test_connection_success(self, conn):
        conn._post = AsyncMock(return_value=_mock_response(200))
        result = await conn.test_connection({"token": "t"})
        assert result is True

    @pytest.mark.asyncio
    async def test_fetch_artifact(self, conn):
        """Regression guard: fetch_artifact must unwrap the GraphQL envelope
        ({"data": {"page": {...}}}) - returning the raw envelope made every
        field unreachable to the rule engine."""
        conn._post = AsyncMock(return_value=_mock_response(200, {"data": {"page": {"id": "1"}}}))
        result = await conn.fetch_artifact("home", {"token": "t", "base_url": "http://w"})
        assert result["id"] == "1"
        assert "data" not in result

    @pytest.mark.asyncio
    async def test_list_artifacts(self, conn):
        resp_data = {"data": {"pages": {"results": [{"id": "1"}]}}}
        conn._post = AsyncMock(return_value=_mock_response(200, resp_data))
        result = await conn.list_artifacts({}, {"token": "t"})
        assert result == [{"id": "1"}]

# ═══════════════════════════════════════════════════════════════════════════════
# TestPlaneConnector  (from test_low_coverage_boost.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestPlaneConnector:
    @pytest.fixture
    def conn(self):
        from features.connectors.infrastructure.gateways.planning.plane_connector import PlaneConnector
        return PlaneConnector()

    @pytest.mark.asyncio
    async def test_fetch_artifact_flattens_state_detail_to_status(self, conn):
        """Plane's "state" field is just a UUID - the readable name lives under
        state_detail. Rules like RV-03 need a flat "status" string."""
        conn._get = AsyncMock(return_value=_mock_response(200, {
            "id": "iss-1", "state": "uuid-1", "state_detail": {"name": "Done", "group": "completed"},
        }))
        result = await conn.fetch_artifact("iss-1", {"api_key": "k", "instance_url": "u", "workspace": "ws"})
        assert result["status"] == "Done"

    @pytest.mark.asyncio
    async def test_list_artifacts(self, conn):
        conn._get = AsyncMock(return_value=_mock_response(200, {"results": [{"id": "1"}]}))
        result = await conn.list_artifacts({}, {"api_key": "k", "instance_url": "u", "workspace": "ws"})
        assert result == [{"id": "1"}]


# ═══════════════════════════════════════════════════════════════════════════════
# TestGiteaConnector  (from test_low_coverage_boost.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestGiteaConnector:
    @pytest.fixture
    def conn(self):
        from features.connectors.infrastructure.gateways.source_control.gitea_connector import GiteaConnector
        return GiteaConnector()

    @pytest.mark.asyncio
    async def test_fetch_artifact_flattens_html_url_and_head_ref(self, conn):
        """RV-09 reads flat "link"/"branch" keys - Gitea's real PR JSON (mirroring
        GitHub's shape) nests them under "html_url" and "head.ref"."""
        conn._get = AsyncMock(return_value=_mock_response(200, {
            "id": 5, "html_url": "https://gitea.io/o/r/pulls/5", "head": {"ref": "feature/x"},
        }))
        result = await conn.fetch_artifact("o/r/5", {"token": "t", "base_url": "https://g"})
        assert result["link"] == "https://gitea.io/o/r/pulls/5"
        assert result["branch"] == "feature/x"
        assert result["accessible"] is True

    @pytest.mark.asyncio
    async def test_list_artifacts_with_owner_repo(self, conn):
        resp = _mock_response(200, {})
        conn._get = AsyncMock(return_value=resp)
        result = await conn.list_artifacts({}, {"token": "t", "owner": "o", "repo": "r"})
        assert result == []

# ═══════════════════════════════════════════════════════════════════════════════
# TestBookStackConnector
# ═══════════════════════════════════════════════════════════════════════════════

class TestBookStackConnector:
    @pytest.fixture
    def conn(self):
        from features.connectors.infrastructure.gateways.documentation.bookstack_connector import BookStackConnector
        return BookStackConnector()

    @pytest.mark.asyncio
    async def test_fetch_artifact_maps_draft_to_status_and_accessible(self, conn):
        """BookStack pages have no "status"/"accessible" fields directly - map
        "draft" to the same "current"/"draft" vocabulary as Confluence/Wiki.js
        so RV-05/RV-10 work the same way across every document connector."""
        conn._get = AsyncMock(return_value=_mock_response(200, {"id": 1, "draft": False, "revision_count": 3}))
        result = await conn.fetch_artifact("1", {"token": "t"})
        assert result["status"] == "current"
        assert result["accessible"] is True
        assert result["version"] == "3"

        conn._get = AsyncMock(return_value=_mock_response(200, {"id": 2, "draft": True}))
        result = await conn.fetch_artifact("2", {"token": "t"})
        assert result["status"] == "draft"


# ═══════════════════════════════════════════════════════════════════════════════
# TestConfluenceConnector  (from test_low_coverage_boost.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestConfluenceConnector:
    @pytest.fixture
    def conn(self):
        from features.connectors.infrastructure.gateways.documentation.confluence_connector import ConfluenceConnector
        return ConfluenceConnector()

    @pytest.mark.asyncio
    async def test_fetch_artifact(self, conn):
        conn._get = AsyncMock(return_value=_mock_response(200, {"id": "123"}))
        result = await conn.fetch_artifact("123", {})
        assert result["id"] == "123"

    @pytest.mark.asyncio
    async def test_list_artifacts(self, conn):
        conn._get = AsyncMock(return_value=_mock_response(200, {"results": [{"id": "1"}]}))
        result = await conn.list_artifacts({}, {})
        assert result == [{"id": "1"}]


# ═══════════════════════════════════════════════════════════════════════════════
# TestClickUpConnector  (from test_low_coverage_boost.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestClickUpConnector:
    @pytest.fixture
    def conn(self):
        from features.connectors.infrastructure.gateways.planning.clickup_connector import ClickUpConnector
        return ClickUpConnector()

    @pytest.mark.asyncio
    async def test_fetch_artifact_flattens_custom_fields_by_name(self, conn):
        """Any ClickUp custom field (whatever name the user gives it, e.g. a
        'planned_tasks' text field for RV-08) must be exposed as a flat
        top-level metadata key, so rule params can reference it directly."""
        conn._get = AsyncMock(return_value=_mock_response(200, {
            "id": "task1",
            "custom_fields": [
                {"id": "cf1", "name": "planned_tasks", "value": "SVAES-1, SVAES-2"},
                {"id": "cf2", "name": "no_value_field", "value": None},
            ],
        }))
        result = await conn.fetch_artifact("task1", {"token": "t"})
        assert result["planned_tasks"] == "SVAES-1, SVAES-2"
        assert result["no_value_field"] is None

    @pytest.mark.asyncio
    async def test_list_artifacts_without_list(self, conn):
        conn._get = AsyncMock(return_value=_mock_response(200, {"tasks": []}))
        result = await conn.list_artifacts({}, {"token": "t", "team_id": "t1"})
        assert result == []


# ═══════════════════════════════════════════════════════════════════════════════
# TestConnectorRegistry  (from test_more_services.py)
# ═══════════════════════════════════════════════════════════════════════════════

# ═══════════════════════════════════════════════════════════════════════════════
# TestBaseHttpConnector  (from test_more_services.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestBaseHttpConnector:
    @pytest.fixture
    def connector(self):
        from features.connectors.infrastructure.gateways.source_control.gitlab_connector import GitLabConnector
        return GitLabConnector()

    async def test_list_artifacts_get_branch(self, connector):
        """Branch: _get_list_json returns None -> use GET request; empty key returns []"""
        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json = MagicMock(return_value={})
        connector._get = AsyncMock(return_value=mock_resp)
        result = await connector.list_artifacts({"state": "opened"}, {"token": "tok"})
        assert result == []

    async def test_get_connect_error_reraises(self, connector):
        """Branch: httpx.ConnectError in _get -> re-raised"""
        with patch("httpx.AsyncClient") as mock_client:
            mock_client.return_value.__aenter__ = AsyncMock(side_effect=httpx.ConnectError("refused"))
            with pytest.raises(httpx.ConnectError):
                await connector._get("https://example.com", {"token": "tok"})

    async def test_post_connect_error_reraises(self, connector):
        """Branch: httpx.ConnectError in _post -> re-raised"""
        with patch("httpx.AsyncClient") as mock_client:
            mock_client.return_value.__aenter__ = AsyncMock(side_effect=httpx.ConnectError("refused"))
            with pytest.raises(httpx.ConnectError):
                await connector._post("https://example.com", {"token": "tok"})

    def test_atlassian_auth_mixin_headers(self):
        """Branch: AtlassianAuthMixin builds Basic Auth header with email:api_token"""
        import base64
        from features.connectors.infrastructure.gateways.base_http_connector import AtlassianAuthMixin
        mixin = AtlassianAuthMixin()
        headers = mixin._build_headers({"email": "u@x.com", "api_token": "tok"})
        assert "Authorization" in headers
        expected = base64.b64encode(b"u@x.com:tok").decode()
        assert headers["Authorization"] == f"Basic {expected}"

# ═══════════════════════════════════════════════════════════════════════════════
# TestConnectorImplementations  (from test_more_services.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestConnectorImplementations:
    """Test connector-specific methods not covered by existing tests."""

    async def test_jira_connector_list_artifacts_get(self):
        """Branch: Jira uses GET for list -> _get called, results_key='issues'"""
        from features.connectors.infrastructure.gateways.task_management.jira_connector import JiraConnector
        connector = JiraConnector()
        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json = MagicMock(return_value={"issues": [{"id": "J-1"}]})
        connector._get = AsyncMock(return_value=mock_resp)
        result = await connector.list_artifacts({}, {"email": "x@x.com", "api_token": "tok", "domain": "test"})
        assert len(result) == 1
        assert result[0]["id"] == "J-1"

    def test_gitlab_connector_get_fetch_url_version_tag(self):
        """Branch: ref is a version tag (vX.Y.Z) -> uses /repository/tags/ endpoint"""
        from features.connectors.infrastructure.gateways.source_control.gitlab_connector import GitLabConnector
        c = GitLabConnector()
        url = c._get_fetch_url("v1.0.0", {"project_id": "83409746"})
        assert "/projects/83409746/repository/tags/v1.0.0" in url
        assert "merge_requests" not in url
        assert "releases" not in url

    async def test_gitlab_connector_fetch_artifact_flattens_web_url_and_source_branch(self):
        """RV-09 reads flat "link"/"branch" keys - GitLab's real MR JSON uses
        "web_url" and "source_branch"."""
        from features.connectors.infrastructure.gateways.source_control.gitlab_connector import GitLabConnector
        c = GitLabConnector()
        c._get = AsyncMock(return_value=_mock_response(200, {
            "id": 1, "web_url": "https://gitlab.com/o/r/-/merge_requests/1", "source_branch": "feature/x",
        }))
        result = await c.fetch_artifact("123/1", {"token": "tok"})
        assert result["link"] == "https://gitlab.com/o/r/-/merge_requests/1"
        assert result["branch"] == "feature/x"
        assert result["accessible"] is True

# ═══════════════════════════════════════════════════════════════════════════════
# TestNotionConnector
# ═══════════════════════════════════════════════════════════════════════════════

class TestNotionConnector:
    @pytest.fixture
    def conn(self):
        from features.connectors.infrastructure.gateways.documentation.notion_connector import NotionConnector
        return NotionConnector()

    @pytest.mark.asyncio
    async def test_fetch_artifact_maps_archived_to_status_and_accessible(self, conn):
        """Notion pages have no "status"/"accessible" field - "archived" is the
        closest native live/dead signal, reusing the same "current" vocabulary
        as the other document connectors so RV-05/RV-10 work consistently."""
        conn._get = AsyncMock(return_value=_mock_response(200, {"id": "p1", "archived": False}))
        result = await conn.fetch_artifact("p1", {"token": "t"})
        assert result["status"] == "current"
        assert result["accessible"] is True

        conn._get = AsyncMock(return_value=_mock_response(200, {"id": "p2", "archived": True}))
        result = await conn.fetch_artifact("p2", {"token": "t"})
        assert result["status"] == "trashed"
        assert result["accessible"] is False

    @pytest.mark.asyncio
    async def test_list_artifacts_with_database_id(self, conn):
        conn._post = AsyncMock(return_value=_mock_response(200, {"results": [{"id": "1"}]}))
        result = await conn.list_artifacts({}, {"token": "tok", "database_id": "db-123"})
        assert result == [{"id": "1"}]

# ═══════════════════════════════════════════════════════════════════════════════
# TestTaigaConnector
# ═══════════════════════════════════════════════════════════════════════════════

class TestTaigaConnector:
    @pytest.fixture
    def conn(self):
        from features.connectors.infrastructure.gateways.planning.taiga_connector import TaigaConnector
        return TaigaConnector()

    @pytest.mark.asyncio
    async def test_fetch_artifact_flattens_status_extra_info_to_status(self, conn):
        """Taiga's "status" is just the numeric status ID (FK) - the readable
        name lives in "status_extra_info". Rules like RV-03 need a flat
        "status" string."""
        conn._get = AsyncMock(return_value=_mock_response(200, {
            "id": 42, "status": 3, "status_extra_info": {"name": "Closed", "is_closed": True},
        }))
        result = await conn.fetch_artifact("42", {"token": "tok"})
        assert result["status"] == "Closed"

    @pytest.mark.asyncio
    async def test_list_artifacts_with_project_slug(self, conn):
        conn._get = AsyncMock(return_value=_mock_response(200, []))
        result = await conn.list_artifacts({"status": "open"}, {"token": "tok", "project_slug": "my-project"})
        assert result == []

# ═══════════════════════════════════════════════════════════════════════════════
# TestAsanaConnector
# ═══════════════════════════════════════════════════════════════════════════════

class TestAsanaConnector:
    @pytest.fixture
    def conn(self):
        from features.connectors.infrastructure.gateways.task_management.asana_connector import AsanaConnector
        return AsanaConnector()

    @pytest.mark.asyncio
    async def test_fetch_artifact(self, conn):
        """Regression guard: Asana wraps single-resource GETs in {"data": {...}}
        just like its list endpoints - without unwrapping, every field
        (including "completed") would be unreachable to the rule engine."""
        conn._get = AsyncMock(return_value=_mock_response(200, {"data": {"id": "task-123", "name": "Test"}}))
        result = await conn.fetch_artifact("task-123", {"token": "tok"})
        assert result["id"] == "task-123"
        assert "data" not in result

    @pytest.mark.asyncio
    async def test_list_artifacts_with_project(self, conn):
        conn._get = AsyncMock(return_value=_mock_response(200, {"data": [{"id": "1"}]}))
        result = await conn.list_artifacts({}, {"token": "tok", "project_gid": "proj-123"})
        assert result == [{"id": "1"}]

# ═══════════════════════════════════════════════════════════════════════════════
# TestBitbucketConnector
# ═══════════════════════════════════════════════════════════════════════════════

class TestBitbucketConnector:
    @pytest.fixture
    def conn(self):
        from features.connectors.infrastructure.gateways.source_control.bitbucket_connector import BitbucketConnector
        return BitbucketConnector()

    @pytest.mark.asyncio
    async def test_fetch_artifact_flattens_links_and_source_branch(self, conn):
        """RV-09 reads flat "link"/"branch" keys - Bitbucket's real PR JSON nests
        them under "links.html.href" and "source.branch.name"."""
        conn._get = AsyncMock(return_value=_mock_response(200, {
            "id": 123,
            "links": {"html": {"href": "https://bitbucket.org/o/r/pull-requests/123"}},
            "source": {"branch": {"name": "feature/x"}},
        }))
        result = await conn.fetch_artifact("owner/repo/123", {"token": "tok"})
        assert result["link"] == "https://bitbucket.org/o/r/pull-requests/123"
        assert result["branch"] == "feature/x"
        assert result["accessible"] is True

    @pytest.mark.asyncio
    async def test_list_artifacts_with_owner_repo(self, conn):
        conn._get = AsyncMock(return_value=_mock_response(200, {"values": [{"id": "1"}]}))
        result = await conn.list_artifacts({}, {"token": "tok", "owner": "o", "repo": "r"})
        assert result == [{"id": "1"}]

# ═══════════════════════════════════════════════════════════════════════════════
# TestGitHubConnector
# ═══════════════════════════════════════════════════════════════════════════════

class TestGitHubConnector:
    @pytest.fixture
    def conn(self):
        from features.connectors.infrastructure.gateways.source_control.github_connector import GitHubConnector
        return GitHubConnector()

    @pytest.mark.asyncio
    async def test_fetch_artifact_flattens_html_url_and_head_ref(self, conn):
        """RV-09 reads flat "link"/"branch" keys - GitHub's real PR JSON nests
        them under "html_url" and "head.ref"."""
        conn._get = AsyncMock(return_value=_mock_response(200, {
            "id": 42, "html_url": "https://github.com/o/r/pull/42", "head": {"ref": "feature/x"},
        }))
        result = await conn.fetch_artifact("owner/repo/42", {"token": "tok"})
        assert result["link"] == "https://github.com/o/r/pull/42"
        assert result["branch"] == "feature/x"
        assert result["accessible"] is True

    @pytest.mark.asyncio
    async def test_list_artifacts_with_owner_repo(self, conn):
        conn._get = AsyncMock(return_value=_mock_response(200, []))
        result = await conn.list_artifacts({}, {"token": "tok", "owner": "o", "repo": "r"})
        assert result == []
