"""Regresiones de los cinco hallazgos críticos de la auditoría del 2026-12-24."""
import hashlib
import hmac
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from features.identity.domain.user import User
from features.projects_releases.domain.release import Release
from shared.domain.enums import ArtifactType, ReleaseStatus, UserRole
from shared.domain.exceptions import ValidationError

_VERDICTS = [
    ReleaseStatus.VALIDA,
    ReleaseStatus.NO_VALIDA,
    ReleaseStatus.CON_ADVERTENCIAS,
    ReleaseStatus.INCOMPLETA,
]
_FROZEN = [ReleaseStatus.EN_VERIFICACION, ReleaseStatus.ARCHIVADA]


def _release(status=ReleaseStatus.BORRADOR, **overrides) -> Release:
    values = dict(
        id=uuid4(), name="r", version="1.0.0", project_id=uuid4(), profile_id=uuid4(),
        created_by=uuid4(), status=status, artifacts=[MagicMock()],
    )
    values.update(overrides)
    return Release(**values)


def _user(role: UserRole, organization_id=None) -> User:
    return User(
        id=uuid4(), email=f"{uuid4()}@example.com", hashed_password="h", display_name="u",
        role=role, is_active=True, organization_ids=[organization_id] if organization_id else [],
    )


# ── C1: solo un administrador global otorga o toca el rol ADMIN ──────────────

def _user_service(*users: User):
    from features.identity.application.use_cases.user_service import UserService

    by_id = {u.id: u for u in users}
    user_repo = AsyncMock()
    user_repo.get_by_id = AsyncMock(side_effect=by_id.get)
    user_repo.get_by_email = AsyncMock(
        side_effect=lambda email: next((u for u in users if u.email == email), None)
    )
    user_repo.create = AsyncMock(side_effect=lambda u: u)
    user_repo.update = AsyncMock(side_effect=lambda u: u)
    org_repo = AsyncMock()
    org_repo.get_by_id = AsyncMock(return_value=MagicMock(owner_id=uuid4()))
    hasher = MagicMock()
    hasher.hash_password.return_value = "h"
    return UserService(user_repo, org_repo, hasher, audit_logger=MagicMock()), user_repo


class TestAdminRoleEscalation:
    async def test_manager_cannot_invite_an_admin(self):
        org_id = uuid4()
        manager = _user(UserRole.U4, org_id)
        service, user_repo = _user_service(manager)

        with pytest.raises(ValidationError):
            await service.invite_user(org_id, "new@example.com", UserRole.U3, manager.id)
        user_repo.create.assert_not_awaited()

    async def test_manager_cannot_promote_to_admin(self):
        org_id = uuid4()
        manager, member = _user(UserRole.U4, org_id), _user(UserRole.U2, org_id)
        service, user_repo = _user_service(manager, member)

        with pytest.raises(ValidationError):
            await service.update_user_role(member.id, org_id, UserRole.U3, manager.id)
        user_repo.update.assert_not_awaited()

    async def test_manager_changing_an_admin_membership_does_not_demote_them(self):
        org_id = uuid4()
        manager, admin = _user(UserRole.U4, org_id), _user(UserRole.U3, org_id)
        service, _ = _user_service(manager, admin)

        await service.update_user_role(admin.id, org_id, UserRole.U2, manager.id)

        assert admin.is_platform_admin

    async def test_admin_role_is_never_granted_from_an_organization(self):
        org_id = uuid4()
        admin = _user(UserRole.U3)
        service, user_repo = _user_service(admin)

        with pytest.raises(ValidationError):
            await service.invite_user(org_id, "new@example.com", UserRole.U3, admin.id)
        user_repo.create.assert_not_awaited()


class TestPlatformAdminIsIndependentOfOrganizationRole:
    def test_changing_the_organization_role_keeps_platform_admin(self):
        admin = _user(UserRole.U3)

        admin.role = UserRole.U2  # lo que hacen cambiar de organización o ser expulsado

        assert admin.is_platform_admin
        assert admin.role == UserRole.U3
        assert admin.org_role == UserRole.U2

    @pytest.mark.parametrize("new_role,is_admin", [(UserRole.U4, False), (UserRole.U3, True)])
    async def test_only_the_platform_route_grants_or_revokes(self, new_role, is_admin):
        target = _user(UserRole.U2 if is_admin else UserRole.U3)
        service, _ = _user_service(target)

        await service.update_global_role(target.id, new_role, uuid4())

        assert target.is_platform_admin is is_admin
        assert target.role == new_role
        assert target.token_version == 1  # los tokens con el rol anterior dejan de valer

    async def test_repository_stores_both_roles_separately(self):
        from features.identity.infrastructure.persistence.user_repository import SqlUserRepository

        row = MagicMock()
        session = AsyncMock()
        session.get = AsyncMock(return_value=row)
        admin = _user(UserRole.U3)
        admin.role = UserRole.U4
        repository = SqlUserRepository(session)

        with patch.object(repository, "_model_to_entity", return_value=admin):
            await repository.update(admin)

        assert row.is_platform_admin is True
        assert row.role == "MANAGER"


# ── C2: un usuario sin organización no ve releases ───────────────────────────

class TestGlobalReleaseListing:
    @staticmethod
    async def _list(role: UserRole, organization_id):
        from features.projects_releases.infrastructure.api.release_crud import list_global_releases

        service = AsyncMock()
        service.list_org_releases = AsyncMock(return_value=[])
        user = MagicMock(role=role, organization_id=organization_id)
        result = await list_global_releases(current_user=user, service=service)
        return result, service

    async def test_user_without_organization_gets_nothing(self):
        result, service = await self._list(UserRole.U2, None)
        assert result == []
        service.list_org_releases.assert_not_awaited()

    async def test_admin_still_lists_everything(self):
        _, service = await self._list(UserRole.U3, None)
        service.list_org_releases.assert_awaited_once_with(organization_id=None)


# ── C3: el webhook de tag persiste el artefacto ──────────────────────────────

class TestWebhookPersistsArtifact:
    @staticmethod
    def _setup(profile_id):
        from features.connectors.application.use_cases.handle_incoming_webhook import HandleIncomingWebhookUseCase

        org_id = uuid4()
        connector = MagicMock(
            id=uuid4(), organization_id=org_id, connector_type="REPO_CODIGO",
            connector_implementation="GITHUB", webhook_enabled=True, webhook_secret_encrypted=b"x",
        )
        connectors = AsyncMock()
        connectors.get_by_id = AsyncMock(return_value=connector)
        projects = AsyncMock()
        projects.get_by_id = AsyncMock(
            return_value=MagicMock(organization_id=org_id, profile_id=profile_id)
        )
        organizations = AsyncMock()
        organizations.get_by_id = AsyncMock(return_value=MagicMock(owner_id=uuid4()))
        releases, artifacts, verifications = AsyncMock(), AsyncMock(), AsyncMock()
        releases.create_release = AsyncMock(return_value=_release())
        encryptor = MagicMock()
        encryptor.decrypt.return_value = "s3cr3t"
        use_case = HandleIncomingWebhookUseCase(
            connector_repository=connectors, project_repository=projects,
            organization_repository=organizations, release_service=releases,
            artifact_service=artifacts, verification_service=verifications,
            credential_encryptor=encryptor,
        )
        body = b'{"ref_type":"tag","ref":"v1.0.0"}'
        headers = {
            "X-Hub-Signature-256": "sha256=" + hmac.new(b"s3cr3t", body, hashlib.sha256).hexdigest(),
            "X-GitHub-Event": "create",
        }
        call = lambda: use_case.handle_source_control_event(uuid4(), connector.id, body, headers)
        return call, releases, artifacts

    async def test_artifact_is_saved_through_the_artifact_service(self):
        call, _, artifacts = self._setup(profile_id=uuid4())
        await call()
        artifacts.add_artifact.assert_awaited_once()
        assert artifacts.add_artifact.await_args.kwargs["artifact_type"] == ArtifactType.CODIGO

    async def test_project_without_profile_creates_no_orphan_release(self):
        call, releases, _ = self._setup(profile_id=None)
        with pytest.raises(ValidationError):
            await call()
        releases.create_release.assert_not_awaited()


# ── C4: releases sin perfil ──────────────────────────────────────────────────

class TestReleaseWithoutProfile:
    async def test_launch_is_rejected_before_changing_status(self):
        from features.verification.application.use_cases.verification_service import VerificationService

        releases = AsyncMock()
        releases.get_by_id = AsyncMock(return_value=_release(profile_id=None))
        service = VerificationService(
            releases, AsyncMock(), AsyncMock(), MagicMock(),
            credential_encryptor=MagicMock(), audit_logger=MagicMock(),
        )
        with pytest.raises(ValidationError, match="perfil"):
            await service.launch_verification(uuid4(), uuid4())
        releases.update_status.assert_not_awaited()

    async def test_worker_restores_status_when_profile_is_gone(self):
        from features.verification.application.use_cases.run_verification import RunVerification

        release = _release(
            ReleaseStatus.EN_VERIFICACION, profile_id=None, previous_status=ReleaseStatus.VALIDA
        )
        releases, profiles = AsyncMock(), AsyncMock()
        releases.get_by_id = AsyncMock(return_value=release)
        profiles.get_by_id = AsyncMock(return_value=None)
        use_case = RunVerification(
            releases=releases, outcomes=AsyncMock(), profiles=profiles, connectors=AsyncMock(),
            registry=MagicMock(), encryptor=MagicMock(), engine=AsyncMock(), clock=MagicMock(),
            notify=AsyncMock(),
        )
        await use_case.execute(release.id, "task", "manual", lambda *a: None)
        releases.update_status.assert_awaited_once_with(release.id, ReleaseStatus.VALIDA)

    async def test_repository_update_accepts_null_profile_and_author(self):
        from features.projects_releases.infrastructure.persistence import release_repository as module

        row = MagicMock()
        session = AsyncMock()
        session.execute = AsyncMock(return_value=MagicMock(scalar_one_or_none=lambda: row))
        session.__aenter__.return_value = session
        repository = module.SqlReleaseRepository()
        with patch.object(module, "AsyncSessionLocal", return_value=session), \
                patch.object(repository, "_release_from_row", return_value=None):
            await repository.update(_release(profile_id=None, created_by=None))

        assert row.profile_id is None
        assert row.created_by is None


# ── C5: el veredicto no sobrevive a cambios ──────────────────────────────────

def _artifact_service(release: Release):
    from features.projects_releases.application.use_cases.artifact_service import ArtifactService

    artifacts, releases, connectors = AsyncMock(), AsyncMock(), AsyncMock()
    releases.get_by_id = AsyncMock(return_value=release)
    connectors.get_by_id = AsyncMock(return_value=MagicMock(
        organization_id=release.organization_id, connector_implementation="JIRA",
        connector_type="GESTOR_TAREAS",
    ))
    artifacts.find_by_id = AsyncMock(return_value=MagicMock(release_id=release.id))
    return ArtifactService(artifacts, releases, connectors, MagicMock()), artifacts, releases


def _release_service(release: Release):
    from features.projects_releases.application.use_cases.release_service import CreateReleaseUseCase

    releases = AsyncMock()
    releases.get_by_id = AsyncMock(return_value=release)
    return CreateReleaseUseCase(releases, AsyncMock(), AsyncMock(), audit_logger=MagicMock()), releases


class TestVerdictInvalidation:
    @pytest.mark.parametrize("status", _FROZEN)
    async def test_artifacts_are_frozen(self, status):
        release = _release(status)
        service, artifacts, _ = _artifact_service(release)

        with pytest.raises(ValidationError):
            await service.add_artifact(release.id, uuid4(), "JIRA", ArtifactType.TAREA, "J-1")
        with pytest.raises(ValidationError):
            await service.remove_artifact(release.id, uuid4())
        artifacts.save.assert_not_awaited()
        artifacts.delete.assert_not_awaited()

    @pytest.mark.parametrize("status", _VERDICTS)
    async def test_adding_an_artifact_discards_the_verdict(self, status):
        release = _release(status)
        service, _, releases = _artifact_service(release)

        await service.add_artifact(release.id, uuid4(), "JIRA", ArtifactType.TAREA, "J-1")
        releases.update_status.assert_awaited_once_with(release.id, ReleaseStatus.PENDIENTE)

    async def test_removing_an_artifact_discards_the_verdict(self):
        release = _release(ReleaseStatus.VALIDA)
        service, _, releases = _artifact_service(release)

        await service.remove_artifact(release.id, uuid4())
        releases.update_status.assert_awaited_once_with(release.id, ReleaseStatus.PENDIENTE)

    @pytest.mark.parametrize("status", _FROZEN)
    async def test_release_cannot_be_edited_while_frozen(self, status):
        service, releases = _release_service(_release(status))

        with pytest.raises(ValidationError):
            await service.update_release(uuid4(), status=ReleaseStatus.BORRADOR)
        releases.update.assert_not_awaited()

    async def test_changing_version_discards_the_verdict(self):
        service, _ = _release_service(_release(ReleaseStatus.VALIDA))

        updated = await service.update_release(uuid4(), version="2.0.0")
        assert updated.status == ReleaseStatus.PENDIENTE

    async def test_renaming_keeps_the_verdict(self):
        service, _ = _release_service(_release(ReleaseStatus.VALIDA))

        updated = await service.update_release(uuid4(), name="otro")
        assert updated.status == ReleaseStatus.VALIDA

    async def test_release_cannot_be_archived_while_verifying(self):
        service, releases = _release_service(_release(ReleaseStatus.EN_VERIFICACION))

        with pytest.raises(ValidationError):
            await service.update_status(uuid4(), ReleaseStatus.ARCHIVADA)
        releases.update_status.assert_not_awaited()

    async def test_outcome_is_discarded_when_the_release_moved_on(self):
        from features.verification.infrastructure.persistence import verification_outcome_store as module

        releases = AsyncMock()
        releases.complete_verification = AsyncMock(return_value=False)
        results = AsyncMock()
        with patch.object(module, "AsyncSessionLocal"), \
                patch.object(module, "SqlUnitOfWork") as unit_of_work, \
                patch.object(module, "SqlVerificationResultRepository", return_value=results):
            unit_of_work.return_value.transaction.return_value = AsyncMock()
            store = module.SqlVerificationOutcomeStore(lambda session: releases)
            saved = await store.save(MagicMock(), ReleaseStatus.VALIDA, "old-task")

        assert saved is None
        results.save.assert_not_awaited()

    @pytest.mark.parametrize("rowcount,expected", [(1, True), (0, False)])
    async def test_completion_is_conditional_on_status_and_task(self, rowcount, expected):
        from features.projects_releases.infrastructure.persistence.release_repository import SqlReleaseRepository

        session = AsyncMock()
        session.execute = AsyncMock(return_value=MagicMock(rowcount=rowcount))
        completed = await SqlReleaseRepository(session).complete_verification(
            uuid4(), "task-1", ReleaseStatus.VALIDA
        )

        assert completed is expected
        statement = str(session.execute.await_args.args[0])
        assert "release.status =" in statement
        assert "release.pending_task_id" in statement
