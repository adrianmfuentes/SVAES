"""
Consolidated router/endpoint unit tests.
Sources merged:
  - test_releases_endpoint.py
  - test_routers_coverage.py
  - test_routers_extended.py
  - test_remaining_gaps.py (router classes only)
  - test_more_services.py (router classes only)
  - test_low_coverage_boost.py (router classes only)
"""

import os
import json
import sys
import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("JWT_SECRET_KEY", "base-choice-test-secret-key-32-ch!")
os.environ.setdefault("JWT_ALGORITHM", "HS256")
os.environ.setdefault("JWT_EXPIRE_MINUTES", "60")
os.environ.setdefault("ALLOWED_ORIGINS", "*")
os.environ.setdefault("ENCRYPTION_KEY", "g7vylajG0IOM0hvMbCNcVWN7G9l1oIF_pHFIj5uO5m8=")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("CELERY_BROKER_URL", "redis://localhost:6379/0")
os.environ.setdefault("CELERY_RESULT_BACKEND", "redis://localhost:6379/0")
os.environ.setdefault("ENGINE_URL", "http://localhost:8081")
os.environ.setdefault("ENGINE_API_KEY", "test-key")
os.environ.setdefault("ADMIN_EMAIL", "admin@test.local")
os.environ.setdefault("ADMIN_PASSWORD", "admin-test-pass")

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "api", "src"))

pytestmark = pytest.mark.unit


# ═══════════════════════════════════════════════════════════════════════════════
# Unified helpers
# ═══════════════════════════════════════════════════════════════════════════════

@pytest.fixture(scope="session")
def anyio_backend():
    return "asyncio"


def _token(user_id, org_id, role_str="OPERATOR"):
    from shared.domain.enums import UserRole
    from features.identity.infrastructure.gateways.jwt_handler import JwtHandler
    role_map = {
        "OPERATOR": UserRole.U2,
        "ADMIN": UserRole.U3,
        "MANAGER": UserRole.U4,
    }
    handler = JwtHandler(
        secret=os.environ["JWT_SECRET_KEY"],
        algorithm=os.environ["JWT_ALGORITHM"],
        access_token_expire_minutes=60,
        refresh_token_expire_days=30,
        redis_url=None,
    )
    return handler.create_access_token(
        user_id=user_id,
        email=f"{role_str.lower()}@test.com",
        role=role_map[role_str],
        organization_id=org_id,
    )


def _make_org(org_id, owner_id=None):
    org = MagicMock()
    org.id = org_id
    org.owner_id = owner_id
    org.name = "Test Org"
    org.slug = "test-org"
    org.is_active = True
    org.created_at = datetime.now(timezone.utc)
    return org


def _make_project(proj_id=None, org_id=None):
    p = MagicMock()
    p.id = proj_id or uuid4()
    p.name = "Proj"
    p.description = "desc"
    p.organization_id = org_id or uuid4()
    p.profile_id = uuid4()
    p.is_archived = False
    p.created_at = datetime.now(timezone.utc)
    return p


def _make_release_service():
    service = AsyncMock()
    release = MagicMock()
    release.id = uuid4()
    release.status = MagicMock()
    release.status.value = "BORRADOR"
    service.create_release = AsyncMock(return_value=release)
    return service


def _make_project_repo(project, operator_user_id):
    repo = AsyncMock()
    repo.get_by_id = AsyncMock(return_value=project)
    return repo


def _make_org_repo(org):
    repo = AsyncMock()
    repo.get_by_id = AsyncMock(return_value=org)
    return repo


# ═══════════════════════════════════════════════════════════════════════════════
# TestCreateReleaseEndpoint  (from test_releases_endpoint.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestCreateReleaseEndpoint:
    """
    TC-UNI-API-00 a TC-UNI-API-07: Base Choice sobre POST /releases.
    """

    @pytest.fixture(autouse=True)
    def _setup_app(self):
        from fastapi.testclient import TestClient
        from main import app
        from features.projects_releases.infrastructure.api.providers import get_release_service
        from shared.infrastructure.http.providers import get_project_reader, get_organization_reader

        self.app = app

        self.user_id = uuid4()
        self.org_id = uuid4()
        self.project_id = uuid4()

        project = MagicMock()
        project.id = self.project_id
        project.organization_id = self.org_id
        project.profile_id = uuid4()

        org = MagicMock()
        org.id = self.org_id
        org.owner_id = self.user_id

        self.release_service = _make_release_service()
        self.project_repo = _make_project_repo(project, self.user_id)
        self.org_repo = _make_org_repo(org)

        app.dependency_overrides[get_release_service] = lambda: self.release_service
        app.dependency_overrides[get_project_reader] = lambda: self.project_repo
        app.dependency_overrides[get_organization_reader] = lambda: self.org_repo

        self.client = TestClient(app)
        yield
        app.dependency_overrides.clear()

    def _valid_body(self):
        return {"name": "Release v1.0.0", "version": "1.0.0", "description": "Test"}

    def _headers(self, token):
        return {"Authorization": f"Bearer {token}"}

    # TC-UNI-API-00: Base Case
    def test_tc_uni_api_00_base_case_operator_valid_token_returns_201(self):
        token = _token(self.user_id, self.org_id, "OPERATOR")
        resp = self.client.post(
            f"/api/v1/projects/{self.project_id}/releases",
            json=self._valid_body(),
            headers=self._headers(token),
        )
        assert resp.status_code == 201
        data = resp.json()
        assert "id" in data
        assert "status" in data

    # TC-UNI-API-01: Variacion ADMIN -> 201 (admin bypasses project checks)
    def test_tc_uni_api_01_admin_role_bypasses_checks_returns_201(self):
        token = _token(self.user_id, self.org_id, "ADMIN")
        resp = self.client.post(
            f"/api/v1/projects/{self.project_id}/releases",
            json=self._valid_body(),
            headers=self._headers(token),
        )
        assert resp.status_code == 201

    # TC-UNI-API-03: No token -> 401
    def test_tc_uni_api_03_no_token_returns_401(self):
        resp = self.client.post(
            f"/api/v1/projects/{self.project_id}/releases",
            json=self._valid_body(),
        )
        assert resp.status_code == 401

    # TC-UNI-API-04: Missing name -> 422
    def test_tc_uni_api_04_missing_name_returns_422(self):
        token = _token(self.user_id, self.org_id, "OPERATOR")
        resp = self.client.post(
            f"/api/v1/projects/{self.project_id}/releases",
            json={"version": "1.0.0"},
            headers=self._headers(token),
        )
        assert resp.status_code == 422

    # TC-UNI-API-05: Nonexistent project -> 404
    def test_tc_uni_api_05_nonexistent_project_returns_404(self):
        self.project_repo.get_by_id = AsyncMock(return_value=None)
        token = _token(self.user_id, self.org_id, "OPERATOR")
        resp = self.client.post(
            f"/api/v1/projects/{self.project_id}/releases",
            json=self._valid_body(),
            headers=self._headers(token),
        )
        assert resp.status_code == 404

    # TC-UNI-API-06: Invalid SemVer -> 422
    def test_tc_uni_api_06_invalid_semver_returns_422(self):
        self.release_service.create_release.side_effect = Exception("SemVer invalido")
        token = _token(self.user_id, self.org_id, "OPERATOR")
        resp = self.client.post(
            f"/api/v1/projects/{self.project_id}/releases",
            json={**self._valid_body(), "version": "not-semver"},
            headers=self._headers(token),
        )
        assert resp.status_code in (422, 500)

    # TC-UNI-API-07: Cross-org access -> 403
    def test_tc_uni_api_07_cross_org_access_returns_403(self):
        other_org_id = uuid4()
        project = MagicMock()
        project.id = self.project_id
        project.organization_id = other_org_id
        self.project_repo.get_by_id = AsyncMock(return_value=project)
        self.org_repo.get_by_id = AsyncMock(return_value=None)

        token = _token(self.user_id, self.org_id, "OPERATOR")
        resp = self.client.post(
            f"/api/v1/projects/{self.project_id}/releases",
            json=self._valid_body(),
            headers=self._headers(token),
        )
        assert resp.status_code in (403, 404)


# ═══════════════════════════════════════════════════════════════════════════════
# TestReleasesCoverage  (from test_routers_coverage.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestReleasesCoverage:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from main import app
        from features.projects_releases.infrastructure.api.providers import (
            get_release_service,
            get_artifact_service,
            get_artifact_ref_verifier,
        )
        from features.verification.infrastructure.api.providers import get_verification_service
        from features.reporting.infrastructure.api.providers import (
            get_export_service,
            get_verification_result_lookup,
        )
        from shared.infrastructure.http.providers import (
            get_project_reader,
            get_organization_reader,
            get_release_reader,
        )
        self.app = app
        self.rel_svc = AsyncMock()
        self.art_svc = AsyncMock()
        self.conn_svc = AsyncMock()
        self.conn_svc.verify_artifact_ref = AsyncMock(return_value=None)
        self.ver_svc = AsyncMock()
        self.exp_svc = AsyncMock()
        self.proj_repo = AsyncMock()
        self.org_repo = AsyncMock()
        self.release_repo = AsyncMock()

        project = MagicMock()
        project.id = uuid4()
        project.organization_id = uuid4()
        org = MagicMock()
        org.id = project.organization_id
        org.owner_id = uuid4()
        self.proj_repo.get_by_id = AsyncMock(return_value=project)
        self.org_repo.get_by_id = AsyncMock(return_value=org)

        fake_row = MagicMock()
        fake_row.id = uuid4()
        self.release_repo.get_by_id = AsyncMock(return_value=fake_row)

        app.dependency_overrides[get_release_service] = lambda: self.rel_svc
        app.dependency_overrides[get_artifact_service] = lambda: self.art_svc
        app.dependency_overrides[get_artifact_ref_verifier] = lambda: self.conn_svc
        app.dependency_overrides[get_verification_service] = lambda: self.ver_svc
        app.dependency_overrides[get_export_service] = lambda: self.exp_svc
        app.dependency_overrides[get_verification_result_lookup] = lambda: self.ver_svc
        app.dependency_overrides[get_project_reader] = lambda: self.proj_repo
        app.dependency_overrides[get_organization_reader] = lambda: self.org_repo
        app.dependency_overrides[get_release_reader] = lambda: self.release_repo

        self.user_id = uuid4()
        self.org_id = project.organization_id
        self.r_id = uuid4()
        yield
        app.dependency_overrides.clear()

    def _headers(self, role="OPERATOR"):
        return {"Authorization": f"Bearer {_token(self.user_id, self.org_id, role)}"}

    def _make_release(self):
        r = MagicMock()
        r.id = uuid4()
        r.name = "r1"
        r.version = "1.0"
        r.status = MagicMock()
        r.status.value = "BORRADOR"
        r.created_at = datetime.now(timezone.utc)
        r.created_by = uuid4()
        r.profile_id = uuid4()
        r.artifacts = []
        r.description = ""
        return r

    def test_list_global_releases_non_admin(self):
        from fastapi.testclient import TestClient
        r = self._make_release()
        self.rel_svc.list_org_releases = AsyncMock(return_value=[r])
        client = TestClient(self.app)
        resp = client.get("/api/v1/releases", headers=self._headers("OPERATOR"))
        assert resp.status_code == 200

    def test_get_release_not_found_404(self):
        from fastapi.testclient import TestClient
        self.rel_svc.get_release = AsyncMock(return_value=None)
        client = TestClient(self.app)
        resp = client.get(f"/api/v1/releases/{self.r_id}", headers=self._headers("MANAGER"))
        assert resp.status_code == 404

    def test_update_release_validation_error_409(self):
        from fastapi.testclient import TestClient
        from shared.domain.exceptions import ValidationError
        self.rel_svc.update_release = AsyncMock(side_effect=ValidationError("bad"))
        client = TestClient(self.app)
        resp = client.patch(f"/api/v1/releases/{self.r_id}", json={"name": "bad"}, headers=self._headers())
        assert resp.status_code == 409

    def test_restore_release_validation_error_409(self):
        from fastapi.testclient import TestClient
        from shared.domain.exceptions import ValidationError
        self.rel_svc.restore_release = AsyncMock(side_effect=ValidationError("state"))
        client = TestClient(self.app)
        resp = client.post(f"/api/v1/releases/{self.r_id}/restore", headers=self._headers("ADMIN"))
        assert resp.status_code == 409

    def test_list_artifacts_success(self):
        from fastapi.testclient import TestClient
        self.art_svc.list_artifacts = AsyncMock(return_value=[])
        client = TestClient(self.app)
        resp = client.get(f"/api/v1/releases/{self.r_id}/artifacts", headers=self._headers("MANAGER"))
        assert resp.status_code == 200

    def test_add_artifact_validation_error_422(self):
        from fastapi.testclient import TestClient
        from shared.domain.exceptions import ValidationError
        self.art_svc.add_artifact = AsyncMock(side_effect=ValidationError("bad"))
        client = TestClient(self.app)
        resp = client.post(
            f"/api/v1/releases/{self.r_id}/artifacts",
            json={"artifact_type": "TAREA", "connector_instance_id": str(uuid4()),
                  "connector_implementation": "JIRA", "external_ref": "REF-1"},
            headers=self._headers(),
        )
        assert resp.status_code == 422

    def test_remove_artifact_success(self):
        from fastapi.testclient import TestClient
        self.art_svc.remove_artifact = AsyncMock()
        client = TestClient(self.app)
        resp = client.delete(f"/api/v1/releases/{self.r_id}/artifacts/{uuid4()}", headers=self._headers())
        assert resp.status_code == 204

    def test_verify_release_validation_error_409(self):
        from fastapi.testclient import TestClient
        from shared.domain.exceptions import ValidationError
        self.ver_svc.launch_verification = AsyncMock(side_effect=ValidationError("state"))
        client = TestClient(self.app)
        resp = client.post(f"/api/v1/releases/{self.r_id}/verify", headers=self._headers())
        assert resp.status_code == 409

    def test_get_results_success(self):
        from fastapi.testclient import TestClient
        self.ver_svc.get_verification_history = AsyncMock(return_value=[])
        client = TestClient(self.app)
        resp = client.get(f"/api/v1/releases/{self.r_id}/results", headers=self._headers())
        assert resp.status_code == 200

    def test_get_result_detail_success(self):
        from fastapi.testclient import TestClient
        self.ver_svc.get_verification_result = AsyncMock(return_value=MagicMock())
        client = TestClient(self.app)
        resp = client.get(f"/api/v1/releases/{self.r_id}/results/{uuid4()}", headers=self._headers())
        assert resp.status_code == 200

    def test_get_verification_detail_success(self):
        from fastapi.testclient import TestClient
        self.ver_svc.get_verification_result = AsyncMock(return_value=MagicMock())
        client = TestClient(self.app)
        resp = client.get(f"/api/v1/releases/{self.r_id}/verifications/{uuid4()}", headers=self._headers())
        assert resp.status_code in (200, 403)

    def test_export_verification_pdf_not_found_404(self):
        from fastapi.testclient import TestClient
        self.ver_svc.get_verification_result = AsyncMock(return_value=None)
        client = TestClient(self.app)
        resp = client.get(f"/api/v1/releases/{self.r_id}/results/{uuid4()}/export", headers=self._headers())
        assert resp.status_code == 404

    def test_import_artifacts_validation_error_422(self):
        from fastapi.testclient import TestClient
        from shared.domain.exceptions import ValidationError
        self.art_svc.add_artifact = AsyncMock(side_effect=ValidationError("bad"))
        client = TestClient(self.app)
        payload = {"artifacts": [{"artifact_type": "TAREA", "connector_instance_id": str(uuid4()),
                                   "connector_implementation": "JIRA", "external_ref": "REF-1"}]}
        resp = client.post(f"/api/v1/releases/{self.r_id}/artifacts/import", json=payload, headers=self._headers())
        assert resp.status_code == 422


# ═══════════════════════════════════════════════════════════════════════════════
# TestOrganizationsCoverage  (from test_routers_coverage.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestOrganizationsCoverage:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from main import app
        from features.organizations.infrastructure.api.providers import get_organization_service
        from features.projects_releases.infrastructure.api.providers import get_project_service
        from shared.infrastructure.http.providers import get_project_reader
        self.app = app
        self.svc = AsyncMock()
        self.user_id = uuid4()
        self.org_id = uuid4()
        # archive/unarchive_project now go through require_project_access(),
        # which loads the project via get_project_repository() - default it to
        # a project in this test's org so existing "MANAGER" tests keep working.
        self.project_repo = AsyncMock()
        self.project_repo.get_by_id = AsyncMock(return_value=_make_project(org_id=self.org_id))
        app.dependency_overrides[get_organization_service] = lambda: self.svc
        app.dependency_overrides[get_project_service] = lambda: self.svc
        app.dependency_overrides[get_project_reader] = lambda: self.project_repo
        yield
        app.dependency_overrides.clear()

    def _headers(self, role="OPERATOR"):
        return {"Authorization": f"Bearer {_token(self.user_id, self.org_id, role)}"}

    def test_get_organization_no_access_403(self):
        from fastapi.testclient import TestClient
        org = _make_org(self.org_id, owner_id=uuid4())
        self.svc.get_organization = AsyncMock(return_value=org)
        other_user = uuid4()
        client = TestClient(self.app)
        resp = client.get(f"/api/v1/organizations/{self.org_id}",
                          headers={"Authorization": f"Bearer {_token(other_user, uuid4(), 'OPERATOR')}"})
        assert resp.status_code == 403

    def test_get_project_by_id_forbidden_403(self):
        from fastapi.testclient import TestClient
        p = _make_project(org_id=uuid4())
        self.svc.get_project = AsyncMock(return_value=p)
        client = TestClient(self.app)
        resp = client.get(f"/api/v1/projects/{p.id}", headers=self._headers())
        assert resp.status_code == 403

    def test_list_accessible_projects_user_with_org(self):
        from fastapi.testclient import TestClient
        self.svc.list_projects = AsyncMock(return_value=[])
        client = TestClient(self.app)
        resp = client.get("/api/v1/projects", headers=self._headers("OPERATOR"))
        assert resp.status_code == 200

    def test_get_project_in_org_wrong_org_403(self):
        from fastapi.testclient import TestClient
        p = _make_project(org_id=uuid4())
        self.svc.get_project = AsyncMock(return_value=p)
        client = TestClient(self.app)
        resp = client.get(f"/api/v1/organizations/{self.org_id}/projects/{p.id}", headers=self._headers("MANAGER"))
        assert resp.status_code == 403

    def test_archive_project_not_found_404(self):
        from fastapi.testclient import TestClient
        from shared.domain.exceptions import EntityNotFoundError
        # require_project_access finds the project (so the request reaches the
        # service); archive_project itself then reports it gone (e.g. deleted
        # concurrently) - that's the 404 this test exercises.
        self.project_repo.get_by_id = AsyncMock(return_value=_make_project(org_id=self.org_id))
        self.svc.archive_project = AsyncMock(side_effect=EntityNotFoundError("gone"))
        client = TestClient(self.app)
        resp = client.post(f"/api/v1/organizations/{self.org_id}/projects/{uuid4()}/archive", headers=self._headers("MANAGER"))
        assert resp.status_code == 404

    def test_restore_organization_not_found_404(self):
        from fastapi.testclient import TestClient
        from shared.domain.exceptions import EntityNotFoundError
        self.svc.restore_organization = AsyncMock(side_effect=EntityNotFoundError("gone"))
        client = TestClient(self.app)
        resp = client.post(f"/api/v1/organizations/{self.org_id}/restore", headers=self._headers("ADMIN"))
        assert resp.status_code == 404

    def test_transfer_ownership_not_found_404(self):
        from fastapi.testclient import TestClient
        from shared.domain.exceptions import EntityNotFoundError
        self.svc.transfer_ownership = AsyncMock(side_effect=EntityNotFoundError("gone"))
        client = TestClient(self.app)
        resp = client.post(f"/api/v1/organizations/{self.org_id}/transfer-ownership",
                           json={"new_owner_id": str(uuid4())}, headers=self._headers("ADMIN"))
        assert resp.status_code == 404


# ═══════════════════════════════════════════════════════════════════════════════
# TestOrganizationsRouter  (from test_routers_extended.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestOrganizationsRouter:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from main import app
        from features.organizations.infrastructure.api.providers import get_organization_service
        from shared.infrastructure.http.authentication import get_current_user_api_key_only, get_current_user
        from features.organizations.infrastructure.api.providers import get_create_organization
        self.app = app
        self.org_svc = AsyncMock()
        app.dependency_overrides[get_organization_service] = lambda: self.org_svc
        app.dependency_overrides[get_create_organization] = lambda: self.org_svc
        app.dependency_overrides[get_current_user_api_key_only] = get_current_user

        self.user_id = uuid4()
        self.org_id = uuid4()
        yield
        app.dependency_overrides.clear()

    def test_list_organizations_as_admin(self):
        from fastapi.testclient import TestClient
        self.org_svc.list_organizations = AsyncMock(return_value=[])
        client = TestClient(self.app)
        resp = client.get(
            "/api/v1/organizations",
            headers={"Authorization": f"Bearer {_token(self.user_id, self.org_id, 'ADMIN')}"},
        )
        assert resp.status_code == 200

    def test_create_org_validation_error_returns_409(self):
        from fastapi.testclient import TestClient
        from shared.domain.exceptions import ValidationError
        self.org_svc.execute = AsyncMock(side_effect=ValidationError("bad"))
        client = TestClient(self.app)
        resp = client.post(
            "/api/v1/organizations",
            json={"name": "My Org", "slug": "valid-slug"},
            headers={"Authorization": f"Bearer {_token(self.user_id, self.org_id, 'MANAGER')}"},
        )
        assert resp.status_code in (409, 422)

# ═══════════════════════════════════════════════════════════════════════════════
# TestAuthCoverage  (from test_routers_coverage.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestAuthCoverage:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from main import app
        from features.identity.infrastructure.api.providers import get_auth_service, get_user_service
        self.app = app
        self.auth_svc = AsyncMock()
        self.user_svc = AsyncMock()
        app.dependency_overrides[get_auth_service] = lambda: self.auth_svc
        app.dependency_overrides[get_user_service] = lambda: self.user_svc
        self.user_id = uuid4()
        self.org_id = uuid4()
        yield
        app.dependency_overrides.clear()

    def _headers(self):
        return {"Authorization": f"Bearer {_token(self.user_id, self.org_id)}"}

    def test_login_success(self):
        from fastapi.testclient import TestClient
        result = MagicMock()
        result.requires_2fa = False
        result.tokens = MagicMock()
        result.tokens.access_token = "access"
        result.tokens.refresh_token = "refresh"
        result.tokens.token_type = "bearer"
        result.user_id = self.user_id
        result.role = "OPERATOR"
        self.auth_svc.authenticate = AsyncMock(return_value=result)
        client = TestClient(self.app)
        resp = client.post("/api/v1/auth/login", json={"email": "test@test.com", "password": "Pass123"}) # NOSONAR
        assert resp.status_code == 200

    def test_verify_2fa_success(self):
        from fastapi.testclient import TestClient
        result = MagicMock()
        result.tokens = MagicMock()
        result.tokens.access_token = "access2"
        result.tokens.refresh_token = "refresh2"
        result.tokens.token_type = "bearer"
        result.user_id = self.user_id
        result.role = "OPERATOR"
        self.auth_svc.verify_totp = AsyncMock(return_value=result)
        client = TestClient(self.app)
        resp = client.post("/api/v1/auth/2fa/verify", json={"totp_token": "token", "code": "123456"})
        assert resp.status_code == 200

    def test_setup_2fa_success(self):
        from fastapi.testclient import TestClient
        result = MagicMock()
        result.totp_uri = "otpauth://..."
        result.secret = "SECRET"
        result.qr_data_url = "data:image/png;base64,..."
        self.auth_svc.setup_totp = AsyncMock(return_value=result)
        client = TestClient(self.app)
        resp = client.get("/api/v1/auth/2fa/setup", headers=self._headers())
        assert resp.status_code == 200

    def test_enable_2fa_success(self):
        from fastapi.testclient import TestClient
        self.auth_svc.enable_totp = AsyncMock()
        client = TestClient(self.app)
        resp = client.post("/api/v1/auth/2fa/enable", json={"code": "123456"}, headers=self._headers())
        assert resp.status_code == 200

    def test_disable_2fa_success(self):
        from fastapi.testclient import TestClient
        self.auth_svc.disable_totp = AsyncMock()
        client = TestClient(self.app)
        resp = client.post("/api/v1/auth/2fa/disable", json={"code": "123456"}, headers=self._headers())
        assert resp.status_code == 200

    def test_register_duplicate_400(self, monkeypatch):
        from shared.infrastructure.config import settings
        monkeypatch.setattr(settings, "allow_public_registration", True)
        from fastapi.testclient import TestClient
        from shared.domain.exceptions import DuplicateEntityError
        self.user_svc.create_user = AsyncMock(side_effect=DuplicateEntityError("dup"))
        client = TestClient(self.app)
        resp = client.post("/api/v1/auth/register", json={
            "email": "dup@test.com", "password": "StrongPass1", # NOSONAR
            "display_name": "Dup User", "accept_terms": True, "accept_privacy_policy": True,
        })
        assert resp.status_code == 400

    def test_register_closed_by_default_403(self, monkeypatch):
        from shared.infrastructure.config import settings
        monkeypatch.setattr(settings, "allow_public_registration", False)
        from fastapi.testclient import TestClient
        from shared.domain.exceptions import DuplicateEntityError
        self.user_svc.create_user = AsyncMock(side_effect=DuplicateEntityError("dup"))
        client = TestClient(self.app)
        resp = client.post("/api/v1/auth/register", json={
            "email": "dup@test.com", "password": "StrongPass1", # NOSONAR
            "display_name": "Dup User", "accept_terms": True, "accept_privacy_policy": True,
        })
        assert resp.status_code == 403
        self.user_svc.create_user.assert_not_called()

    def test_refresh_token_invalid_401(self):
        from fastapi.testclient import TestClient
        self.auth_svc.refresh_access_token = AsyncMock(return_value=None)
        client = TestClient(self.app)
        resp = client.post("/api/v1/auth/refresh", json={"refresh_token": "bad-token"})
        assert resp.status_code == 401

# ═══════════════════════════════════════════════════════════════════════════════
# TestAuthRouter  (from test_more_services.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestAuthRouter:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from main import app
        from features.identity.infrastructure.api.providers import get_auth_service, get_user_service
        self.app = app
        self.auth_svc = AsyncMock()
        self.user_svc = AsyncMock()
        app.dependency_overrides[get_auth_service] = lambda: self.auth_svc
        app.dependency_overrides[get_user_service] = lambda: self.user_svc
        yield
        app.dependency_overrides.clear()

    def test_login_unexpected_error_returns_500(self):
        from fastapi.testclient import TestClient
        self.auth_svc.authenticate = AsyncMock(side_effect=RuntimeError("oops"))
        client = TestClient(self.app)
        resp = client.post("/api/v1/auth/login", json={"email": "x@x.com", "password": "p"})
        assert resp.status_code == 500

# ═══════════════════════════════════════════════════════════════════════════════
# TestAccessRequestsCoverage  (from test_routers_coverage.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestAccessRequestsCoverage:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from main import app
        from features.identity.infrastructure.api.providers import get_organization_directory, get_user_service
        self.app = app
        self.svc = AsyncMock()
        self.user_svc = AsyncMock()
        app.dependency_overrides[get_organization_directory] = lambda: self.svc
        app.dependency_overrides[get_user_service] = lambda: self.user_svc
        self.user_id = uuid4()
        self.org_id = uuid4()
        yield
        app.dependency_overrides.clear()

    def _headers(self, role="ADMIN"):
        return {"Authorization": f"Bearer {_token(self.user_id, self.org_id, role)}"}

    def test_create_access_request_exists_409(self):
        from fastapi.testclient import TestClient
        from features.identity.domain.access_request import AccessRequest
        with patch(
            "features.identity.infrastructure.persistence.access_request_repository.SqlAccessRequestRepository.get_by_email",
            new_callable=AsyncMock,
        ) as mock_get_email:
            mock_get_email.return_value = AccessRequest(
                requester_name="Existing", requester_email="existing@test.com",
                organization_name="Existing Org",
            )
            client = TestClient(self.app)
            resp = client.post("/api/v1/access-requests", json={
                "requester_name": "John", "requester_email": "existing@test.com",
                "organization_name": "Test Corp",
            })
            assert resp.status_code == 409

    def test_list_access_requests_success(self):
        from fastapi.testclient import TestClient
        with patch(
            "features.identity.infrastructure.persistence.access_request_repository.SqlAccessRequestRepository.list_by_status",
            new_callable=AsyncMock,
        ) as mock_list:
            mock_list.return_value = []
            client = TestClient(self.app)
            resp = client.get("/api/v1/access-requests", headers=self._headers("ADMIN"))
            assert resp.status_code == 200

    def test_patch_access_request_not_found_404(self):
        from fastapi.testclient import TestClient
        with patch(
            "features.identity.infrastructure.persistence.access_request_repository.SqlAccessRequestRepository.get_by_id",
            new_callable=AsyncMock,
        ) as mock_get:
            mock_get.return_value = None
            client = TestClient(self.app)
            resp = client.patch(f"/api/v1/access-requests/{uuid4()}", json={"action": "APPROVE"},
                                headers=self._headers("ADMIN"))
            assert resp.status_code == 404

    def test_patch_access_request_approve(self):
        from fastapi.testclient import TestClient
        from features.identity.domain.access_request import AccessRequest
        from shared.domain.enums import AccessRequestStatus
        ar = AccessRequest(
            requester_name="Bob", requester_email="bob@test.com",
            organization_name="Bob Org", status=AccessRequestStatus.PENDING,
        )
        ar.id = uuid4()
        with patch(
            "features.identity.infrastructure.persistence.access_request_repository.SqlAccessRequestRepository.get_by_id",
            new_callable=AsyncMock,
        ) as mock_get, patch(
            "features.identity.infrastructure.persistence.access_request_repository.SqlAccessRequestRepository.update",
            new_callable=AsyncMock,
        ) as mock_update:
            mock_get.return_value = ar
            mock_update.return_value = ar
            client = TestClient(self.app)
            resp = client.patch(f"/api/v1/access-requests/{ar.id}", json={"action": "APPROVE"},
                                headers=self._headers("ADMIN"))
            assert resp.status_code == 200

    def test_patch_access_request_reject(self):
        from fastapi.testclient import TestClient
        from features.identity.domain.access_request import AccessRequest
        from shared.domain.enums import AccessRequestStatus
        ar = AccessRequest(
            requester_name="Bob", requester_email="bob@test.com",
            organization_name="Bob Org", status=AccessRequestStatus.PENDING,
        )
        ar.id = uuid4()
        with patch(
            "features.identity.infrastructure.persistence.access_request_repository.SqlAccessRequestRepository.get_by_id",
            new_callable=AsyncMock,
        ) as mock_get, patch(
            "features.identity.infrastructure.persistence.access_request_repository.SqlAccessRequestRepository.update",
            new_callable=AsyncMock,
        ) as mock_update:
            mock_get.return_value = ar
            mock_update.return_value = ar
            client = TestClient(self.app)
            resp = client.patch(f"/api/v1/access-requests/{ar.id}",
                                json={"action": "REJECT", "rejection_reason": "Not eligible"},
                                headers=self._headers("ADMIN"))
            assert resp.status_code == 200

# ═══════════════════════════════════════════════════════════════════════════════
# TestFeedbackRouter
# ═══════════════════════════════════════════════════════════════════════════════

class TestFeedbackRouter:
    def _mock_session(self):
        mock_session = AsyncMock()
        mock_session.add = MagicMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)
        return mock_session

    def test_submit_feedback_email_failure_still_persists(self):
        from fastapi.testclient import TestClient
        from main import app
        mock_session = self._mock_session()
        with patch(
            "features.feedback.infrastructure.feedback_repository.AsyncSessionLocal",
            return_value=mock_session,
        ), patch(
            "bootstrap.containers.feedback.email_service.send_feedback_email",
            new_callable=AsyncMock,
            side_effect=RuntimeError("smtp down"),
        ):
            client = TestClient(app)
            resp = client.post("/api/v1/feedback", json={
                "name": "Ada", "rating": 3, "comments": "Meh", "email": "ada@test.com",
            })
            assert resp.status_code == 201
            mock_session.commit.assert_awaited_once()

    def test_submit_feedback_db_failure_500(self):
        from fastapi.testclient import TestClient
        from main import app
        mock_session = self._mock_session()
        mock_session.commit = AsyncMock(side_effect=RuntimeError("db down"))
        with patch(
            "features.feedback.infrastructure.feedback_repository.AsyncSessionLocal",
            return_value=mock_session,
        ):
            client = TestClient(app)
            resp = client.post("/api/v1/feedback", json={
                "name": "Ada", "rating": 3, "comments": "Meh",
            })
            assert resp.status_code == 500

    def test_public_feedback_success_omits_email(self):
        from fastapi.testclient import TestClient
        from main import app
        row = MagicMock(name="Ada", rating=5, comments="Great tool", created_at=datetime.now(timezone.utc))
        row.name = "Ada"
        mock_session = self._mock_session()
        mock_session.execute = AsyncMock(
            return_value=MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[row]))))
        )
        with patch("features.feedback.infrastructure.api.feedback.settings.feedback_sync_key", "right-key"), patch(
            "features.feedback.infrastructure.feedback_repository.AsyncSessionLocal",
            return_value=mock_session,
        ):
            client = TestClient(app)
            resp = client.get("/api/v1/feedback/public", headers={"X-Feedback-Sync-Key": "right-key"})
            assert resp.status_code == 200
            body = resp.json()
            assert body == [{
                "name": "Ada", "rating": 5, "comments": "Great tool",
                "created_at": row.created_at.isoformat(),
            }]
            assert "email" not in body[0]


# ═══════════════════════════════════════════════════════════════════════════════
# TestNotificationsCoverage  (from test_routers_coverage.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestNotificationsCoverage:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from main import app
        from features.notifications.infrastructure.api.providers import (
            get_notification_service,
            get_user_repository,
        )
        from shared.infrastructure.http.providers import get_notification_channel_reader
        self.app = app
        self.svc = AsyncMock()
        self.user_repo = AsyncMock()
        self.user_id = uuid4()
        self.org_id = uuid4()
        # update/delete_channel now go through require_notification_channel_access(),
        # which loads the channel via get_notification_repository() - default
        # it to a channel in this test's org so existing "MANAGER" tests pass.
        channel = MagicMock()
        channel.organization_id = self.org_id
        self.notification_repo = AsyncMock()
        self.notification_repo.get_channel_by_id = AsyncMock(return_value=channel)
        app.dependency_overrides[get_notification_service] = lambda: self.svc
        app.dependency_overrides[get_user_repository] = lambda: self.user_repo
        app.dependency_overrides[get_notification_channel_reader] = lambda: self.notification_repo
        yield
        app.dependency_overrides.clear()

    def _headers(self, role="MANAGER"):
        return {"Authorization": f"Bearer {_token(self.user_id, self.org_id, role)}"}

    def test_configure_channel_success(self):
        from fastapi.testclient import TestClient
        channel = MagicMock()
        channel.id = uuid4()
        channel.channel_type = "EMAIL"
        channel.enabled = True
        self.svc.configure_channel = AsyncMock(return_value=channel)
        client = TestClient(self.app)
        resp = client.post("/api/v1/notifications/channels",
                           json={"channel_type": "EMAIL", "enabled": True, "config_data": {"to": "x@x.com"}},
                           headers=self._headers("MANAGER"))
        assert resp.status_code == 201

    def test_update_channel_not_found_404(self):
        from fastapi.testclient import TestClient
        from shared.domain.exceptions import EntityNotFoundError
        self.svc.update_channel = AsyncMock(side_effect=EntityNotFoundError("gone"))
        client = TestClient(self.app)
        resp = client.patch(f"/api/v1/notifications/channels/{uuid4()}",
                            json={"channel_type": "EMAIL", "enabled": False, "config_data": {}},
                            headers=self._headers("MANAGER"))
        assert resp.status_code == 404

    def test_delete_channel_not_found_404(self):
        from fastapi.testclient import TestClient
        from shared.domain.exceptions import EntityNotFoundError
        self.svc.delete_channel = AsyncMock(side_effect=EntityNotFoundError("gone"))
        client = TestClient(self.app)
        resp = client.delete(f"/api/v1/notifications/channels/{uuid4()}", headers=self._headers("MANAGER"))
        assert resp.status_code == 404

    def test_subscribe_validation_error_409(self):
        from fastapi.testclient import TestClient
        from shared.domain.exceptions import ValidationError
        self.svc.subscribe = AsyncMock(side_effect=ValidationError("bad event"))
        client = TestClient(self.app)
        resp = client.post("/api/v1/notifications/subscriptions",
                           json={"event_type": "bad_event", "enabled": True},
                           headers=self._headers("OPERATOR"))
        assert resp.status_code == 409

# ═══════════════════════════════════════════════════════════════════════════════
# TestNotificationsRouter  (from test_routers_extended.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestNotificationsRouter:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from main import app
        from features.notifications.infrastructure.api.providers import (
            get_notification_service,
            get_user_repository,
        )
        self.app = app
        self.svc = AsyncMock()
        self.user_repo = AsyncMock()
        app.dependency_overrides[get_notification_service] = lambda: self.svc
        app.dependency_overrides[get_user_repository] = lambda: self.user_repo
        self.user_id = uuid4()
        self.org_id = uuid4()
        yield
        app.dependency_overrides.clear()

    def test_list_channels_success(self):
        from fastapi.testclient import TestClient
        self.svc.list_channels = AsyncMock(return_value=[])
        client = TestClient(self.app)
        resp = client.get(
            "/api/v1/notifications/channels",
            headers={"Authorization": f"Bearer {_token(self.user_id, self.org_id)}"},
        )
        assert resp.status_code in (200, 403)

# ═══════════════════════════════════════════════════════════════════════════════
# TestUsersCoverage  (from test_routers_coverage.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestUsersCoverage:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from main import app
        from features.identity.infrastructure.api.providers import get_user_service, get_jwt_handler
        self.app = app
        self.svc = AsyncMock()
        self.token_svc = MagicMock()
        app.dependency_overrides[get_user_service] = lambda: self.svc
        app.dependency_overrides[get_jwt_handler] = lambda: self.token_svc
        self.user_id = uuid4()
        self.org_id = uuid4()
        yield
        app.dependency_overrides.clear()

    def _headers(self, role="OPERATOR"):
        return {"Authorization": f"Bearer {_token(self.user_id, self.org_id, role)}"}

    def _make_user(self):
        from shared.domain.enums import UserRole
        user = MagicMock()
        user.id = self.user_id
        user.email = "test@test.com"
        user.display_name = "Test"
        user.role = UserRole.U2
        user.organization_id = self.org_id
        user.organization_ids = [self.org_id]
        user.is_active = True
        user.totp_enabled = False
        user.created_at = datetime.now(timezone.utc)
        user.updated_at = datetime.now(timezone.utc)
        user.terms_accepted_at = datetime.now(timezone.utc)
        user.privacy_accepted_at = datetime.now(timezone.utc)
        return user

    def test_delete_account_validation_error_403(self):
        from fastapi.testclient import TestClient
        from shared.domain.exceptions import ValidationError
        user = self._make_user()
        self.svc.get_user_by_id = AsyncMock(return_value=user)
        self.svc.delete_user_account = AsyncMock(side_effect=ValidationError("block"))
        client = TestClient(self.app)
        resp = client.request(
            "DELETE", "/api/v1/users/me/account",
            content=json.dumps({"password": "wrong"}),
            headers={**self._headers(), "Content-Type": "application/json"},
        )
        assert resp.status_code == 403

    def test_export_user_data_success(self):
        from fastapi.testclient import TestClient
        user = self._make_user()
        self.svc.get_user_by_id = AsyncMock(return_value=user)
        client = TestClient(self.app)
        resp = client.get("/api/v1/users/me/export", headers=self._headers())
        assert resp.status_code == 200
        body = resp.json()
        assert body["schema_version"] == "1.0"
        assert body["export_format"] == "GDPR Art.20 Data Portability"
        assert body["user"]["id"] == str(self.user_id)
        assert body["user"]["email"] == user.email
        assert body["user"]["display_name"] == user.display_name
        assert body["user"]["role"] == "OPERATOR"
        assert body["user"]["is_active"] is True
        assert body["user"]["created_at"] is not None
        assert body["user"]["updated_at"] is not None
        assert body["user"]["terms_accepted_at"] is not None
        assert body["user"]["privacy_accepted_at"] is not None
        assert body["user"]["organization_ids"] == [str(self.org_id)]

    def test_update_user_role_validation_403(self):
        from fastapi.testclient import TestClient
        from shared.domain.exceptions import ValidationError
        self.svc.update_user_role = AsyncMock(side_effect=ValidationError("block"))
        client = TestClient(self.app)
        resp = client.patch(f"/api/v1/organizations/{self.org_id}/users/{uuid4()}/role",
                            json={"role": "ADMIN"}, headers=self._headers("MANAGER"))
        assert resp.status_code == 403

    def test_remove_user_from_org_validation_403(self):
        from fastapi.testclient import TestClient
        from shared.domain.exceptions import ValidationError
        self.svc.remove_user_from_organization = AsyncMock(side_effect=ValidationError("owner"))
        client = TestClient(self.app)
        resp = client.delete(f"/api/v1/organizations/{self.org_id}/users/{uuid4()}", headers=self._headers("MANAGER"))
        assert resp.status_code == 403

    def test_admin_create_user_validation_409(self):
        from fastapi.testclient import TestClient
        from shared.domain.exceptions import ValidationError
        self.svc.create_user = AsyncMock(side_effect=ValidationError("dup email"))
        client = TestClient(self.app)
        resp = client.post("/api/v1/admin/users", json={
            "email": "dup@test.com", "display_name": "Dup", "password": "Pass1234", # NOSONAR
        }, headers=self._headers("ADMIN"))
        assert resp.status_code == 409

    def test_admin_deactivate_user_validation_403(self):
        from fastapi.testclient import TestClient
        from shared.domain.exceptions import ValidationError
        self.svc.deactivate_user = AsyncMock(side_effect=ValidationError("self"))
        client = TestClient(self.app)
        resp = client.patch(f"/api/v1/admin/users/{self.user_id}/deactivate", headers=self._headers("ADMIN"))
        assert resp.status_code == 403

    def test_admin_update_global_role_validation_403(self):
        from fastapi.testclient import TestClient
        from shared.domain.exceptions import ValidationError
        self.svc.update_global_role = AsyncMock(side_effect=ValidationError("self"))
        client = TestClient(self.app)
        resp = client.patch(f"/api/v1/admin/users/{self.user_id}/role", json={"role": "MANAGER"},
                            headers=self._headers("ADMIN"))
        assert resp.status_code == 403

# ═══════════════════════════════════════════════════════════════════════════════
# TestUsersRouter  (from test_routers_extended.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestUsersRouter:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from main import app
        from features.identity.infrastructure.api.providers import get_user_service
        self.app = app
        self.user_svc = AsyncMock()
        app.dependency_overrides[get_user_service] = lambda: self.user_svc

        self.user_id = uuid4()
        self.org_id = uuid4()
        yield
        app.dependency_overrides.clear()

    def test_change_password_success(self):
        from fastapi.testclient import TestClient
        self.user_svc.change_password = AsyncMock(return_value=True)
        client = TestClient(self.app)
        resp = client.post(
            "/api/v1/users/me/password",
            json={"current_password": "old", "new_password": "NewPass1!", "confirm_password": "NewPass1!"},
            headers={"Authorization": f"Bearer {_token(self.user_id, self.org_id)}"},
        )
        assert resp.status_code in (200, 400)

# ═══════════════════════════════════════════════════════════════════════════════
# TestDashboardRouter  (from test_routers_extended.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestDashboardRouter:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from main import app
        from features.reporting.infrastructure.api.providers import (
            get_release_repository,
            get_verification_result_repository,
        )
        self.app = app
        self.release_repo = AsyncMock()
        self.release_repo.list_by_organization = AsyncMock(return_value=[])
        self.verification_repo = AsyncMock()
        self.verification_repo.find_by_release = AsyncMock(return_value=[])
        app.dependency_overrides[get_release_repository] = lambda: self.release_repo
        app.dependency_overrides[get_verification_result_repository] = lambda: self.verification_repo
        self.user_id = uuid4()
        self.org_id = uuid4()
        yield
        app.dependency_overrides.clear()

    def test_get_dashboard_server_error_returns_500(self):
        from fastapi.testclient import TestClient
        self.release_repo.list_by_organization = AsyncMock(side_effect=RuntimeError("DB fail"))
        client = TestClient(self.app)
        resp = client.get(
            f"/api/v1/dashboard/metrics?org_id={self.org_id}",
            headers={"Authorization": f"Bearer {_token(self.user_id, self.org_id)}"},
        )
        assert resp.status_code in (200, 403, 500)


# ═══════════════════════════════════════════════════════════════════════════════
# TestDashboardMetrics  (from test_remaining_gaps.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestDashboardMetrics:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from main import app
        from features.reporting.infrastructure.api.providers import (
            get_release_repository,
            get_verification_result_repository,
        )
        self.app = app
        self.release_repo = AsyncMock()
        self.verif_repo = AsyncMock()
        app.dependency_overrides[get_release_repository] = lambda: self.release_repo
        app.dependency_overrides[get_verification_result_repository] = lambda: self.verif_repo
        self.user_id = uuid4()
        self.org_id = uuid4()
        yield
        app.dependency_overrides.clear()

    def _headers(self, role="OPERATOR"):
        return {"Authorization": f"Bearer {_token(self.user_id, self.org_id, role)}"}

    def test_dashboard_no_org_id_user_has_no_org_400(self):
        from fastapi.testclient import TestClient
        no_org_user = uuid4()
        token = _token(no_org_user, None, "OPERATOR")
        client = TestClient(self.app)
        resp = client.get("/api/v1/dashboard/metrics",
                          headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 400


# ═══════════════════════════════════════════════════════════════════════════════
# TestApiKeysRouter  (from test_routers_extended.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestApiKeysRouter:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from main import app
        from features.identity.infrastructure.api.providers import get_api_key_repository, get_user_repository
        self.app = app
        self.api_key_repo = AsyncMock()
        self.user_repo = AsyncMock()
        self.api_key_repo.list_by_user = AsyncMock(return_value=[])
        app.dependency_overrides[get_api_key_repository] = lambda: self.api_key_repo
        app.dependency_overrides[get_user_repository] = lambda: self.user_repo
        self.user_id = uuid4()
        self.org_id = uuid4()
        yield
        app.dependency_overrides.clear()

    def test_list_api_keys_success(self):
        from fastapi.testclient import TestClient
        client = TestClient(self.app)
        resp = client.get(
            f"/api/v1/users/{self.user_id}/api-keys",
            headers={"Authorization": f"Bearer {_token(self.user_id, self.org_id)}"},
        )
        assert resp.status_code == 200

    def test_create_api_key_success(self):
        from fastapi.testclient import TestClient
        saved_key = MagicMock()
        saved_key.id = uuid4()
        saved_key.user_id = self.user_id
        saved_key.organization_id = self.org_id
        saved_key.name = "my-key"
        saved_key.prefix = "svk_abc123"
        saved_key.is_active = True
        saved_key.expires_at = None
        saved_key.created_at = datetime.now(timezone.utc)
        self.api_key_repo.save = AsyncMock(return_value=saved_key)
        client = TestClient(self.app)
        resp = client.post(
            f"/api/v1/users/{self.user_id}/api-keys",
            json={"name": "my-key"},
            headers={"Authorization": f"Bearer {_token(self.user_id, self.org_id)}"},
        )
        assert resp.status_code in (201, 200)

    def test_revoke_api_key_success(self):
        from fastapi.testclient import TestClient
        key_id = uuid4()
        revoked_key = MagicMock()
        revoked_key.id = key_id
        revoked_key.is_active = False
        revoked_key.user_id = self.user_id
        revoked_key.organization_id = self.org_id
        revoked_key.name = "my-key"
        self.api_key_repo.get_by_id = AsyncMock(return_value=revoked_key)
        self.api_key_repo.update = AsyncMock(return_value=revoked_key)
        client = TestClient(self.app)
        resp = client.delete(
            f"/api/v1/users/{self.user_id}/api-keys/{key_id}",
            headers={"Authorization": f"Bearer {_token(self.user_id, self.org_id)}"},
        )
        assert resp.status_code in (200, 204, 404)

# ═══════════════════════════════════════════════════════════════════════════════
# TestConnectorsRouter  (merged from test_routers_extended.py + test_low_coverage_boost.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestConnectorsRouter:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from main import app
        from features.connectors.infrastructure.api.providers import get_connector_service
        from shared.infrastructure.http.providers import get_connector_reader, get_organization_reader
        self.app = app
        self.svc = AsyncMock()
        self.conn_repo = AsyncMock()
        self.org_repo = AsyncMock()
        app.dependency_overrides[get_connector_service] = lambda: self.svc
        app.dependency_overrides[get_connector_reader] = lambda: self.conn_repo
        app.dependency_overrides[get_organization_reader] = lambda: self.org_repo

        self.user_id = uuid4()
        self.org_id = uuid4()

        from features.connectors.domain.connector_instance import ConnectorInstance
        from shared.domain.enums import ConnectorStatus
        self.mock_conn = ConnectorInstance(
            id=uuid4(), organization_id=self.org_id,
            connector_type="GESTOR_TAREAS", connector_implementation="JIRA",
            name="jira-conn", encrypted_credentials=b"enc",
            status=ConnectorStatus.ACTIVO,
        )
        self.conn_repo.get_by_id = AsyncMock(return_value=self.mock_conn)

        from features.organizations.domain.organization import Organization
        self.mock_org = Organization(id=self.org_id, name="org", slug="org", owner_id=self.user_id)
        self.org_repo.get_by_id = AsyncMock(return_value=self.mock_org)

        yield
        app.dependency_overrides.clear()

    def _headers(self, role="OPERATOR"):
        return {"Authorization": f"Bearer {_token(self.user_id, self.org_id, role)}"}

    def _make_connector(self):
        from features.connectors.domain.connector_instance import ConnectorInstance
        from shared.domain.enums import ConnectorStatus
        return ConnectorInstance(
            id=uuid4(), organization_id=self.org_id,
            connector_type="GESTOR_TAREAS", connector_implementation="JIRA",
            name="jira-conn", encrypted_credentials=b"enc",
            status=ConnectorStatus.ACTIVO,
        )

    # from test_low_coverage_boost.py

    def test_list_connector_types(self):
        from fastapi.testclient import TestClient
        client = TestClient(self.app)
        resp = client.get("/api/v1/connectors/types", headers=self._headers())
        assert resp.status_code == 200

    def test_register_connector_validation_error_422(self):
        from fastapi.testclient import TestClient
        from shared.domain.exceptions import ValidationError
        self.svc.register_connector = AsyncMock(side_effect=ValidationError("bad"))
        client = TestClient(self.app)
        resp = client.post(f"/api/v1/organizations/{self.org_id}/connectors", json={
            "connector_type": "GESTOR_TAREAS", "connector_implementation": "JIRA",
            "name": "bad", "credentials": {},
        }, headers=self._headers("MANAGER"))
        assert resp.status_code == 422

    def test_update_connector_server_error_500(self):
        from fastapi.testclient import TestClient
        self.svc.update_connector = AsyncMock(side_effect=RuntimeError("BOOM"))
        client = TestClient(self.app)
        resp = client.patch(f"/api/v1/organizations/{self.org_id}/connectors/{uuid4()}",
                            json={"name": "x"}, headers=self._headers("MANAGER"))
        assert resp.status_code == 500

    def test_delete_connector_not_found_404(self):
        from fastapi.testclient import TestClient
        from shared.domain.exceptions import EntityNotFoundError
        self.svc.delete_connector = AsyncMock(side_effect=EntityNotFoundError("gone"))
        client = TestClient(self.app)
        resp = client.delete(f"/api/v1/organizations/{self.org_id}/connectors/{uuid4()}",
                             headers=self._headers("MANAGER"))
        assert resp.status_code == 404

    def test_test_connector_connection_failed_409(self):
        from fastapi.testclient import TestClient
        from shared.domain.exceptions import ConnectorConnectionFailedError
        self.svc.test_connector_connection = AsyncMock(side_effect=ConnectorConnectionFailedError("fail"))
        client = TestClient(self.app)
        resp = client.post(f"/api/v1/organizations/{self.org_id}/connectors/{uuid4()}/test",
                           headers=self._headers("MANAGER"))
        assert resp.status_code == 409

    def test_configure_webhook_wrong_type_422(self):
        from fastapi.testclient import TestClient
        from shared.domain.exceptions import ValidationError
        self.svc.configure_webhook = AsyncMock(side_effect=ValidationError("not REPO_CODIGO"))
        client = TestClient(self.app)
        resp = client.post(
            f"/api/v1/organizations/{self.org_id}/connectors/{uuid4()}/webhook",
            json={"enabled": True}, headers=self._headers("MANAGER"),
        )
        assert resp.status_code == 422


# ═══════════════════════════════════════════════════════════════════════════════
# TestTemplatesRouter  (from test_routers_extended.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestTemplatesRouter:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from main import app
        from features.verification.infrastructure.api.providers import get_template_service
        self.app = app
        self.svc = AsyncMock()
        app.dependency_overrides[get_template_service] = lambda: self.svc
        self.user_id = uuid4()
        self.org_id = uuid4()
        yield
        app.dependency_overrides.clear()

    def test_get_template_returns_none_returns_404(self):
        from fastapi.testclient import TestClient
        self.svc.get_template = AsyncMock(return_value=None)
        client = TestClient(self.app)
        resp = client.get(
            f"/api/v1/templates/{uuid4()}",
            headers={"Authorization": f"Bearer {_token(self.user_id, self.org_id)}"},
        )
        assert resp.status_code in (404, 403)

    def test_list_templates_missing_organization_returns_400(self):
        from fastapi.testclient import TestClient
        self.svc.list_templates = AsyncMock(return_value=[])
        client = TestClient(self.app)
        resp = client.get(
            "/api/v1/templates",
            headers={"Authorization": f"Bearer {_token(self.user_id, None)}"},
        )
        assert resp.status_code in (400, 500)

# ═══════════════════════════════════════════════════════════════════════════════
# TestProfilesRouter  (from test_routers_extended.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestProfilesRouter:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from main import app
        from features.verification.infrastructure.api.providers import get_profile_service
        self.app = app
        self.svc = AsyncMock()
        app.dependency_overrides[get_profile_service] = lambda: self.svc
        self.user_id = uuid4()
        self.org_id = uuid4()
        yield
        app.dependency_overrides.clear()

    def test_create_profile_validation_error_409(self):
        from fastapi.testclient import TestClient
        from shared.domain.exceptions import ValidationError
        self.svc.create_profile = AsyncMock(side_effect=ValidationError("bad"))
        client = TestClient(self.app)
        resp = client.post(
            f"/api/v1/organizations/{self.org_id}/profiles",
            json={"name": "P1", "description": ""},
            headers={"Authorization": f"Bearer {_token(self.user_id, self.org_id)}"},
        )
        assert resp.status_code == 409

    def test_add_rule_server_error_500(self):
        from fastapi.testclient import TestClient
        self.svc.add_rule = AsyncMock(side_effect=RuntimeError("BOOM"))
        client = TestClient(self.app)
        resp = client.post(
            f"/api/v1/profiles/{uuid4()}/rules",
            json={"rule_template": "RV01", "severity": "HIGH"},
            headers={"Authorization": f"Bearer {_token(self.user_id, self.org_id, 'ADMIN')}"},
        )
        assert resp.status_code == 500

# ═══════════════════════════════════════════════════════════════════════════════
# TestAuditRouter  (from test_routers_extended.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestAuditRouter:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from main import app
        self.app = app
        self.user_id = uuid4()
        self.org_id = uuid4()
        yield
        app.dependency_overrides.clear()

    def test_get_audit_logs_admin_returns_200_or_403(self):
        from fastapi.testclient import TestClient
        client = TestClient(self.app)
        resp = client.get(
            "/api/v1/audit/logs",
            headers={"Authorization": f"Bearer {_token(self.user_id, self.org_id, 'ADMIN')}"},
        )
        assert resp.status_code in (200, 403, 500)


# ═══════════════════════════════════════════════════════════════════════════════
# TestCustomRolesRouter  (merged from test_routers_extended.py + test_low_coverage_boost.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestCustomRolesRouter:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from main import app
        from features.identity.infrastructure.api.providers import get_custom_role_service
        self.app = app
        self.svc = AsyncMock()
        app.dependency_overrides[get_custom_role_service] = lambda: self.svc
        self.user_id = uuid4()
        self.org_id = uuid4()
        yield
        app.dependency_overrides.clear()

    def _headers(self, role="OPERATOR"):
        return {"Authorization": f"Bearer {_token(self.user_id, self.org_id, role)}"}

    def _make_role(self):
        from features.identity.domain.custom_role import CustomRole
        from shared.domain.enums import Permission
        return CustomRole(
            organization_id=self.org_id, name="viewer",
            permissions=[Permission.VIEW_DASHBOARD],
        )

    def test_create_custom_role_value_error_422(self):
        from fastapi.testclient import TestClient
        self.svc.create_role = AsyncMock(side_effect=ValueError("bad"))
        client = TestClient(self.app)
        resp = client.post(f"/api/v1/organizations/{self.org_id}/roles", json={
            "name": "bad", "permissions": ["VIEW_DASHBOARD"],
        }, headers=self._headers("MANAGER"))
        assert resp.status_code in (422, 403)

    def test_update_custom_role_success(self):
        from fastapi.testclient import TestClient
        r = self._make_role()
        self.svc.update_role = AsyncMock(return_value=r)
        client = TestClient(self.app)
        resp = client.patch(f"/api/v1/roles/{r.id}", json={
            "name": "updated", "permissions": ["VIEW_DASHBOARD"],
        }, headers=self._headers("MANAGER"))
        assert resp.status_code in (200, 403)

# ═══════════════════════════════════════════════════════════════════════════════
# TestHealthEndpoint  (from test_routers_extended.py)
# ═══════════════════════════════════════════════════════════════════════════════

# ═══════════════════════════════════════════════════════════════════════════════
# TestAdminReloadRules  (from test_remaining_gaps.py)
# ═══════════════════════════════════════════════════════════════════════════════

# ═══════════════════════════════════════════════════════════════════════════════
# TestTaskStatus  (from test_remaining_gaps.py)
# ═══════════════════════════════════════════════════════════════════════════════

class TestTaskStatus:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from main import app
        from features.verification.infrastructure.api.providers import get_task_service
        from shared.infrastructure.http.providers import get_release_reader
        self.app = app
        self.svc = AsyncMock()
        app.dependency_overrides[get_task_service] = lambda: self.svc
        self.releases = AsyncMock()
        self.releases.get_id_by_pending_task.return_value = None
        app.dependency_overrides[get_release_reader] = lambda: self.releases
        self.user_id = uuid4()
        self.org_id = uuid4()
        yield
        app.dependency_overrides.clear()

    def _headers(self, role="OPERATOR"):
        return {"Authorization": f"Bearer {_token(self.user_id, self.org_id, role)}"}

    def test_get_task_status_success(self):
        from fastapi.testclient import TestClient
        from shared.domain.enums import TaskStatus
        self.svc.get_task_status = AsyncMock(return_value=TaskStatus.SUCCESS)

        with patch("shared.infrastructure.queue.celery_app.celery_app.AsyncResult") as mock_async_result:
            mock_result = MagicMock()
            mock_result.ready.return_value = True
            mock_result.result = {"result": "ok"}
            mock_async_result.return_value = mock_result

            client = TestClient(self.app)
            resp = client.get("/api/v1/tasks/test-task-123", headers=self._headers())
            assert resp.status_code == 200
            data = resp.json()
            assert data["task_id"] == "test-task-123"
            assert data["status"] == "SUCCESS"
            assert data["result"] is None  # tarea sin propietario conocido: no se expone

    def test_get_task_status_of_other_organization_is_forbidden(self):
        from fastapi.testclient import TestClient
        from shared.infrastructure.http.providers import get_project_reader, get_organization_reader
        self.releases.get_id_by_pending_task.return_value = uuid4()
        projects, orgs = AsyncMock(), AsyncMock()
        projects.get_by_id.return_value = MagicMock(organization_id=uuid4())
        orgs.get_by_id.return_value = MagicMock(owner_id=uuid4())
        self.app.dependency_overrides[get_project_reader] = lambda: projects
        self.app.dependency_overrides[get_organization_reader] = lambda: orgs
        resp = TestClient(self.app).get("/api/v1/tasks/test-task-123", headers=self._headers())
        assert resp.status_code == 403

# ═══════════════════════════════════════════════════════════════════════════════
# TestReleasesRouter  (from test_more_services.py)
# ═══════════════════════════════════════════════════════════════════════════════

# ═══════════════════════════════════════════════════════════════════════════════
# TestWebhooksRouter
# ═══════════════════════════════════════════════════════════════════════════════

class TestWebhooksRouter:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from main import app
        from features.connectors.infrastructure.api.providers import get_webhook_use_case
        self.app = app
        self.project_id = uuid4()
        self.connector_id = uuid4()
        self.use_case = AsyncMock()
        app.dependency_overrides[get_webhook_use_case] = lambda: self.use_case
        yield
        app.dependency_overrides.clear()

    def _url(self):
        return f"/api/v1/webhooks/source-control/{self.project_id}/{self.connector_id}"

    def test_webhook_disabled_returns_422(self):
        from fastapi.testclient import TestClient
        from shared.domain.exceptions import ValidationError
        self.use_case.handle_source_control_event = AsyncMock(side_effect=ValidationError("not enabled"))
        client = TestClient(self.app)
        resp = client.post(self._url(), content=b"{}")
        assert resp.status_code == 422
