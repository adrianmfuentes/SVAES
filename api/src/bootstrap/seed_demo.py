"""Datos demo para entorno de desarrollo. Idempotente: se omite si la org demo ya existe."""
import asyncio
import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from features.identity.infrastructure.gateways.password_hasher import BcryptPasswordHasher
from features.verification.domain.rule_names import RULE_NAMES
from features.verification.infrastructure.persistence.result_model import VerificationResultModel
from shared.domain.enums import ReleaseStatus, UserRole, VerdictType
from shared.infrastructure.config import Settings
from shared.infrastructure.database.get_async_session import AsyncSessionLocal
from shared.infrastructure.database.models.artifact_model import ArtifactModel
from shared.infrastructure.database.models.organization_model import OrganizationModel
from shared.infrastructure.database.models.profile_model import VerificationProfileModel
from shared.infrastructure.database.models.project_model import ProjectModel
from shared.infrastructure.database.models.release_model import ReleaseModel
from shared.infrastructure.database.models.user_membership_model import UserMembershipModel
from shared.infrastructure.database.models.user_model import UserModel

_log = logging.getLogger(__name__)

DEMO_ORG_SLUG = "demo-org"
DEMO_PASSWORD = "demo_dev_pass"

_USERS = [
    ("manager@demo.local", "Marta Manager", UserRole.U4),
    ("operator@demo.local", "Oscar Operador", UserRole.U2),
    ("operator2@demo.local", "Olga Operadora", UserRole.U2),
]

# (nombre, descripción)
_PROJECTS = [
    ("Portal Ciudadano", "Portal web de trámites online."),
    ("Plataforma de Pagos", "Pasarela de pagos y conciliación."),
    ("App Móvil Interna", "App para empleados (iOS/Android)."),
]

# (proyecto idx, versión, estado, veredicto, reglas con error, reglas con warning, días atrás)
_RELEASES = [
    (0, "1.0.0", ReleaseStatus.VALIDA, VerdictType.VALID, [], [], 40),
    (0, "1.1.0", ReleaseStatus.CON_ADVERTENCIAS, VerdictType.VALID_WITH_WARNINGS, [], ["RV-03", "RV-09"], 20),
    (0, "1.2.0", ReleaseStatus.NO_VALIDA, VerdictType.INVALID, ["RV-02", "RV-07"], ["RV-04"], 6),
    (0, "2.0.0", ReleaseStatus.BORRADOR, None, [], [], 1),
    (1, "0.9.0", ReleaseStatus.VALIDA, VerdictType.VALID, [], [], 30),
    (1, "1.0.0", ReleaseStatus.PENDIENTE, None, [], [], 3),
    (2, "0.1.0", ReleaseStatus.NO_VALIDA, VerdictType.INVALID, ["RV-01", "RV-05", "RV-10"], [], 12),
    (2, "0.2.0", ReleaseStatus.BORRADOR, None, [], [], 2),
]

_ARTIFACTS = [
    ("GITHUB", "CODIGO", "demo/{p}#release-{v}", "Rama de release"),
    ("JIRA", "TAREA", "DEMO-{n}", "Épica de la entrega"),
    ("CONFLUENCE", "DOCUMENTO", "DOC/Manual-{v}", "Manual de usuario"),
    ("NOTION", "PLAN", "PLAN/{v}", "Plan de entrega"),
    ("JIRA_SM", "CAMBIO", "CHG-{n}", "Solicitud de cambio"),
]


def _rule_results(errors: list[str], warnings: list[str]) -> tuple[list[dict], dict]:
    results = []
    for rule_id, label in RULE_NAMES.items():
        if rule_id in errors:
            status, msg = "ERROR", f"{label}: incumplida (dato demo)"
        elif rule_id in warnings:
            status, msg = "WARNING", f"{label}: advertencia (dato demo)"
        elif rule_id == "RV-06":
            status, msg = "NO_EVALUADA", f"{label}: sin valor configurado"
        else:
            status, msg = "OK", f"{label}: correcta"
        results.append({"rule_id": rule_id, "status": status, "message": msg})
    count = lambda s: sum(1 for r in results if r["status"] == s)  # noqa: E731
    summary = {
        "TOTAL": len(results),
        "OK": count("OK"),
        "ERROR": count("ERROR"),
        "WARNING": count("WARNING"),
        "NOT_EVALUATED": count("NO_EVALUADA"),
    }
    return results, summary


async def seed_demo_data(settings: Settings) -> None:
    if settings.environment.lower() not in ("development", "dev", "local"):
        return

    async with AsyncSessionLocal() as session:
        exists = await session.execute(
            select(OrganizationModel.id).where(OrganizationModel.slug == DEMO_ORG_SLUG)
        )
        if exists.scalar_one_or_none() is not None:
            _log.info("Demo data already present. Skipping.")
            return

        taken = await session.execute(
            select(UserModel.email).where(UserModel.email.in_([u[0] for u in _USERS]))
        )
        if taken.first() is not None:
            _log.warning("Demo user emails already in use. Skipping demo seed.")
            return

        now = datetime.now(timezone.utc)
        hashed = await asyncio.to_thread(BcryptPasswordHasher().hash_password, DEMO_PASSWORD)

        org = OrganizationModel(
            id=uuid.uuid4(), name="Organización Demo", slug=DEMO_ORG_SLUG,
            is_active=True, created_at=now, updated_at=now,
        )
        session.add(org)
        await session.flush()

        users: list[UserModel] = []
        for email, name, role in _USERS:
            u = UserModel(
                id=uuid.uuid4(), email=email, hashed_password=hashed, display_name=name,
                role=role.value, organization_id=org.id, is_active=True,
                terms_accepted_at=now, privacy_accepted_at=now,
                created_at=now, updated_at=now,
            )
            session.add(u)
            users.append(u)
        await session.flush()

        org.owner_id = users[0].id  # pyright: ignore[reportAttributeAccessIssue]
        for u, (_e, _n, role) in zip(users, _USERS):
            session.add(UserMembershipModel(
                id=uuid.uuid4(), organization_id=org.id, user_id=u.id, role=role, created_at=now,
            ))

        system_profile = (await session.execute(
            select(VerificationProfileModel).where(VerificationProfileModel.is_system == True).limit(1)  # noqa: E712
        )).scalar_one_or_none()
        profile_id = system_profile.id if system_profile else None

        projects: list[ProjectModel] = []
        for name, desc in _PROJECTS:
            p = ProjectModel(
                id=uuid.uuid4(), name=name, description=desc, organization_id=org.id,
                profile_id=profile_id, is_archived=False, created_at=now, updated_at=now,
            )
            session.add(p)
            projects.append(p)
        await session.flush()

        n = 100
        for pidx, version, status, verdict, errs, warns, days in _RELEASES:
            created = now - timedelta(days=days)
            rel = ReleaseModel(
                id=uuid.uuid4(), project_id=projects[pidx].id, profile_id=profile_id,
                version=version, status=status, name=f"Entrega {version}",
                description=f"Entrega demo {version} de {projects[pidx].name}.",
                created_by=users[1 + (pidx % 2)].id, created_at=created, updated_at=created,
            )
            session.add(rel)
            await session.flush()

            for impl, atype, ref, desc in _ARTIFACTS:
                n += 1
                session.add(ArtifactModel(
                    id=uuid.uuid4(), release_id=rel.id, connector_instance_id=None,
                    connector_implementation=impl, artifact_type=atype,
                    external_ref=ref.format(p=projects[pidx].name.split()[0].lower(), v=version, n=n),
                    description=desc, artifact_metadata={"demo": True}, created_at=created,
                ))

            if verdict is not None:
                rules, summary = _rule_results(errs, warns)
                session.add(VerificationResultModel(
                    id=uuid.uuid4(), release_id=rel.id, verdict=verdict.value,
                    duration_ms=800 + n * 3, summary=summary, rule_results=rules,
                    profile_snapshot={}, executed_at=created + timedelta(hours=1),
                ))

        await session.commit()
        _log.info(
            "Demo data seeded: org=%s, %d users (password=%s), %d projects, %d releases.",
            DEMO_ORG_SLUG, len(users), DEMO_PASSWORD, len(projects), len(_RELEASES),
        )
