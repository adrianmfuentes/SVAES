import logging
from uuid import UUID

from features.verification.application.ports.i_template_repository import ITemplateRepository
from features.verification.domain.template import Template
from shared.domain.exceptions import EntityNotFoundError, DuplicateEntityError
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent


_log = logging.getLogger(__name__)


class CloneTemplate:
    """Copia una plantilla a una organización."""

    def __init__(self, template_repository: ITemplateRepository, *, audit_logger: IAuditLogger) -> None:
        self._template_repo = template_repository
        self._audit_logger = audit_logger

    async def execute(
        self,
        template_id: UUID,
        new_name: str,
        target_organization_id: UUID,
        requested_by: UUID,
    ):
        original = await self._template_repo.get_by_id(template_id)
        if not original:
            raise EntityNotFoundError(f"Plantilla no encontrada: {template_id}")

        existing = await self._template_repo.list_by_organization(target_organization_id, limit=1000)
        if any(t.name == new_name and not t.is_archived for t in existing):
            raise DuplicateEntityError(f"Ya existe una plantilla con el nombre: {new_name}")

        cloned = Template(
            organization_id=target_organization_id,
            name=new_name,
            description=original.description,
            profile_id=original.profile_id,
            created_by=requested_by,
            project_name_template=original.project_name_template,
        )
        created = await self._template_repo.create(cloned)

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.TEMPLATE_CLONED,
            user_id=requested_by,
            organization_id=target_organization_id,
            resource_type="template",
            resource_id=created.id,
            details={"original_id": str(template_id), "new_name": new_name},
        ))
        _log.info("Template cloned: by=%s from=%s to=%s org=%s", requested_by, template_id, created.id, target_organization_id)

        return created
