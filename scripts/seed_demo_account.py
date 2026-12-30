"""Puebla datos demo en dos organizaciones para un manager y un operario existentes.

Reutiliza el catálogo de bootstrap.seed_demo. Se ejecuta dentro del contenedor de la API:

    docker exec -i -w /app/src svaes-api python - <email-manager> <email-operario> < scripts/seed_demo_account.py

Idempotente: cada organización ya existente se omite.
"""
import asyncio
import sys
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from bootstrap.seed_demo import _ARTIFACTS, _PROJECTS, _RELEASES, _rule_results
from shared.domain.enums import UserRole
from shared.infrastructure.database.get_async_session import AsyncSessionLocal
from shared.infrastructure.database.models.artifact_model import ArtifactModel
from shared.infrastructure.database.models.organization_model import OrganizationModel
from shared.infrastructure.database.models.profile_model import VerificationProfileModel
from shared.infrastructure.database.models.project_model import ProjectModel
from shared.infrastructure.database.models.release_model import ReleaseModel
from shared.infrastructure.database.models.user_membership_model import UserMembershipModel
from shared.infrastructure.database.models.user_model import UserModel
from features.verification.infrastructure.persistence.result_model import VerificationResultModel


_LAB_PROJECTS = [
    ("Gestor Documental", "Archivo y firma de documentos."),
    ("Panel de Métricas", "Cuadros de mando de calidad."),
    ("API de Integraciones", "Servicios para terceros."),
]


async def seed(manager_email: str, operator_email: str) -> None:
    async with AsyncSessionLocal() as session:
        users = []
        for email in (manager_email, operator_email):
            found = (await session.execute(select(UserModel).where(UserModel.email == email))).scalar_one_or_none()
            if found is None:
                sys.exit(f"No existe el usuario {email}")
            users.append(found)
        manager, operator = users

        await _seed_org(session, f"demo-{manager.id.hex[:8]}", "Organización Demo", _PROJECTS,
                        ((manager, UserRole.U4), (operator, UserRole.U2)), operator)
        # Segunda organización solo del manager, para que la web le muestre el selector.
        await _seed_org(session, f"lab-{manager.id.hex[:8]}", "Laboratorio Demo", _LAB_PROJECTS,
                        ((manager, UserRole.U4),), manager)
        await session.commit()


async def _seed_org(session, slug: str, name: str, catalog, members, creator: UserModel) -> None:
    if (await session.execute(select(OrganizationModel.id).where(OrganizationModel.slug == slug))).first():
        print(f"La organización {slug} ya existe; se omite.")
        return

    now = datetime.now(timezone.utc)
    org = OrganizationModel(
        id=uuid.uuid4(), name=name, slug=slug,
        is_active=True, created_at=now, updated_at=now,
    )
    session.add(org)
    await session.flush()
    org.owner_id = members[0][0].id

    for member, role in members:
        session.add(UserMembershipModel(
            id=uuid.uuid4(), organization_id=org.id, user_id=member.id, role=role, created_at=now,
        ))
        if member.organization_id is None:
            member.organization_id = org.id

    profile_id = (await session.execute(
        select(VerificationProfileModel.id).where(VerificationProfileModel.is_system.is_(True)).limit(1)
    )).scalar_one_or_none()

    projects = [
        ProjectModel(
            id=uuid.uuid4(), name=project_name, description=desc, organization_id=org.id,
            profile_id=profile_id, is_archived=False, created_at=now, updated_at=now,
        )
        for project_name, desc in catalog
    ]
    session.add_all(projects)
    await session.flush()

    n = 100
    for pidx, version, status, verdict, errors, warnings, days in _RELEASES:
        project = projects[pidx]
        created = now - timedelta(days=days)
        release = ReleaseModel(
            id=uuid.uuid4(), project_id=project.id, profile_id=profile_id,
            version=version, status=status, name=f"Entrega {version}",
            description=f"Entrega demo {version} de {project.name}.",
            created_by=creator.id, created_at=created, updated_at=created,
        )
        session.add(release)
        await session.flush()

        for implementation, artifact_type, ref, description in _ARTIFACTS:
            n += 1
            session.add(ArtifactModel(
                id=uuid.uuid4(), release_id=release.id, connector_instance_id=None,
                connector_implementation=implementation, artifact_type=artifact_type,
                external_ref=ref.format(p=project.name.split()[0].lower(), v=version, n=n),
                description=description, artifact_metadata={"demo": True}, created_at=created,
            ))

        if verdict is not None:
            rules, summary = _rule_results(errors, warnings)
            session.add(VerificationResultModel(
                id=uuid.uuid4(), release_id=release.id, verdict=verdict.value,
                duration_ms=800 + n * 3, summary=summary, rule_results=rules,
                profile_snapshot={}, executed_at=created + timedelta(hours=1),
            ))

    print(f"OK {slug}: {len(projects)} proyectos, {len(_RELEASES)} releases.")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Uso: seed_demo_account.py <email-manager> <email-operario>")
    asyncio.run(seed(sys.argv[1], sys.argv[2]))
