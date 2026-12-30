"""Puebla datos demo en una cuenta existente, sin crear usuarios nuevos.

Reutiliza el catálogo de bootstrap.seed_demo. Se ejecuta dentro del contenedor de la API:

    docker exec -i -w /app/src svaes-api python - <email> < scripts/seed_demo_account.py

Idempotente: se omite si la organización demo de esa cuenta ya existe.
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


async def seed(email: str) -> None:
    async with AsyncSessionLocal() as session:
        user = (await session.execute(select(UserModel).where(UserModel.email == email))).scalar_one_or_none()
        if user is None:
            sys.exit(f"No existe el usuario {email}")

        slug = f"demo-{user.id.hex[:8]}"
        if (await session.execute(select(OrganizationModel.id).where(OrganizationModel.slug == slug))).first():
            print(f"La organización {slug} ya existe; no se hace nada.")
            return

        now = datetime.now(timezone.utc)
        org = OrganizationModel(
            id=uuid.uuid4(), name="Organización Demo", slug=slug,
            is_active=True, created_at=now, updated_at=now,
        )
        session.add(org)
        await session.flush()
        org.owner_id = user.id

        session.add(UserMembershipModel(
            id=uuid.uuid4(), organization_id=org.id, user_id=user.id, role=UserRole.U4, created_at=now,
        ))
        if user.organization_id is None:
            user.organization_id = org.id

        profile_id = (await session.execute(
            select(VerificationProfileModel.id).where(VerificationProfileModel.is_system.is_(True)).limit(1)
        )).scalar_one_or_none()

        projects = [
            ProjectModel(
                id=uuid.uuid4(), name=name, description=desc, organization_id=org.id,
                profile_id=profile_id, is_archived=False, created_at=now, updated_at=now,
            )
            for name, desc in _PROJECTS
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
                created_by=user.id, created_at=created, updated_at=created,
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

        await session.commit()
        print(f"OK {slug}: {len(projects)} proyectos, {len(_RELEASES)} releases.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Uso: seed_demo_account.py <email>")
    asyncio.run(seed(sys.argv[1]))
