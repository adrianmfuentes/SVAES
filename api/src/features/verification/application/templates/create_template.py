import logging
from typing import Optional
from uuid import UUID

from features.verification.application.ports.i_template_repository import ITemplateRepository
from features.verification.application.ports.i_profile_repository import IProfileRepository
from features.verification.domain.template import Template
from shared.domain.exceptions import EntityNotFoundError, DuplicateEntityError
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent


_log = logging.getLogger(__name__)


class CreateTemplate:
    """Crea una plantilla a partir de un perfil."""

    def __init__(
        self,
        template_repository: ITemplateRepository,
        profile_repository: IProfileRepository,
        *,
        audit_logger: IAuditLogger,
    ) -> None:
        self._template_repo = template_repository
        self._profile_repo = profile_repository
        self._audit_logger = audit_logger

    async def execute(
        self,
        name: str,
        description: str,
        profile_id: UUID,
        created_by: UUID,
        organization_id: UUID,
        project_name_template: Optional[str] = None,
    ):
        existing = await self._template_repo.list_by_organization(organization_id, limit=1000)
        if any(t.name == name and not t.is_archived for t in existing):
            raise DuplicateEntityError(f"Ya existe una plantilla con el nombre: {name}")

        profile = await self._profile_repo.get_by_id(profile_id)
        if not profile:
            raise EntityNotFoundError(f"Perfil no encontrado: {profile_id}")

        template = Template(
            organization_id=organization_id,
            name=name,
            description=description,
            profile_id=profile_id,
            created_by=created_by,
            project_name_template=project_name_template,
        )
        created = await self._template_repo.create(template)

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.TEMPLATE_CREATED,
            user_id=created_by,
            organization_id=organization_id,
            resource_type="template",
            resource_id=created.id,
            details={"name": name, "profile_id": str(profile_id)},
        ))
        _log.info("Template created: by=%s org=%s name=%s", created_by, organization_id, name)

        return created
