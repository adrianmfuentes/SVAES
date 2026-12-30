import logging
from typing import Optional
from uuid import UUID

from features.verification.application.ports.i_template_repository import ITemplateRepository
from shared.domain.exceptions import EntityNotFoundError
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent


_log = logging.getLogger(__name__)


class UpdateTemplate:
    """Modifica una plantilla."""

    def __init__(self, template_repository: ITemplateRepository, *, audit_logger: IAuditLogger) -> None:
        self._template_repo = template_repository
        self._audit_logger = audit_logger

    async def execute(
        self,
        template_id: UUID,
        name: Optional[str] = None,
        description: Optional[str] = None,
        is_archived: Optional[bool] = None,
    ):
        template = await self._template_repo.get_by_id(template_id)
        if not template:
            raise EntityNotFoundError(f"Plantilla no encontrada: {template_id}")

        if name is not None:
            template.name = name
        if description is not None:
            template.description = description
        if is_archived is not None:
            template.is_archived = is_archived

        updated = await self._template_repo.update(template)

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.TEMPLATE_UPDATED,
            user_id=template.created_by,
            organization_id=template.organization_id,
            resource_type="template",
            resource_id=template_id,
            details={"name": template.name},
        ))
        _log.info("Template updated: id=%s org=%s", template_id, template.organization_id)

        return updated
