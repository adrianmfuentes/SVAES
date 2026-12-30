"""Unit tests for credential encryption and verification result processing."""

import os
import sys
import pytest
from uuid import uuid4

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("ENVIRONMENT", "test")

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "api", "src"))

pytestmark = pytest.mark.unit

VALID_FERNET_KEY = "g7vylajG0IOM0hvMbCNcVWN7G9l1oIF_pHFIj5uO5m8=" # NOSONAR


# ── helpers ──────────────────────────────────────────────────────────────────

# ── 8. pseudonymize ──────────────────────────────────────────────────────────

# ── 9. _get_connector_for_rule ───────────────────────────────────────────────

class TestGetConnectorForRule:
    """Unit tests for rule_results._get_connector_for_rule."""

    @pytest.fixture(autouse=True)
    def _import(self):
        from features.verification.application.execution.rule_results import _get_connector_for_rule
        self.fn = _get_connector_for_rule

    def _make_rule(self, connector_instance_id=None, params=None):
        from features.verification.domain.verification_rule import VerificationRule
        return VerificationRule(
            profile_id=uuid4(),
            rule_template="RV-03",
            connector_instance_id=connector_instance_id,
            params=params or {},
        )

    def test_falls_through_to_artifact_type_when_connector_missing(self):
        """Rule has connector_instance_id but it's not in connector_names →
        falls back to artifact_type_connector (the bug-fix case)."""
        cid = uuid4()
        rule = self._make_rule(connector_instance_id=cid)
        connector_names = {}  # connector deleted / not found
        artifact_type_connector = {"TAREA": "Jira"}
        result = self.fn("RV-03", {}, {"RV-03": rule}, connector_names, artifact_type_connector)
        assert result == "Jira"

    def test_artifact_fetch_error_returns_empty_on_invalid_uuid(self):
        """artifact_fetch_error with bad UUID → returns empty string."""
        rule_result = {"connector_instance_id": "not-a-uuid"}
        result = self.fn("artifact_fetch_error", rule_result, {}, {})
        assert result == ""

# ── 10. _enrich_rule_results ─────────────────────────────────────────────────

class TestEnrichRuleResults:
    """Conector mostrado por instancia de regla y reglas sin conector."""

    @pytest.fixture(autouse=True)
    def _import(self):
        from features.verification.application.execution.rule_results import _enrich_rule_results
        self.fn = _enrich_rule_results

    def _make_rule(self, connector_instance_id=None):
        from features.verification.domain.verification_rule import VerificationRule
        return VerificationRule(
            profile_id=uuid4(),
            rule_template="RV-03",
            connector_instance_id=connector_instance_id,
            params={},
        )

    def test_repeated_template_uses_its_own_connector(self):
        cid_a, cid_b = uuid4(), uuid4()
        rule_a, rule_b = self._make_rule(cid_a), self._make_rule(cid_b)
        result_data = {"rule_results": [
            {"rule_id": "RV-03", "instance_id": str(r.id), "status": "OK", "message": None}
            for r in (rule_a, rule_b)
        ]}
        lookup = {str(r.id): r for r in (rule_a, rule_b)}
        self.fn(result_data, lookup, {cid_a: "Jira", cid_b: "Linear"}, {})
        assert [r["connector"] for r in result_data["rule_results"]] == ["Jira", "Linear"]
        assert [r["status"] for r in result_data["rule_results"]] == ["OK", "OK"]
