import logging
from typing import List
from uuid import UUID

from features.identity.application.ports.i_custom_role_repository import ICustomRoleRepository
from features.identity.domain.custom_role import CustomRole
from shared.domain.enums import Permission
from shared.domain.exceptions import DuplicateEntityError, ValidationError
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent


_log = logging.getLogger(__name__)


class CreateRole:
    """Crea un rol personalizado."""

    def __init__(self, custom_role_repository: ICustomRoleRepository, *, audit_logger: IAuditLogger) -> None:
        self._repo = custom_role_repository
        self._audit_logger = audit_logger

    async def execute(self, organization_id: UUID, name: str, permissions: List[Permission], requested_by: UUID) -> CustomRole:
        existing = await self._repo.list_by_organization(organization_id)
        if any(r.name == name for r in existing):
            raise DuplicateEntityError(f"Ya existe un rol con el nombre: {name}")

        if not permissions:
            raise ValidationError("El rol debe tener al menos un permiso")

        role = CustomRole(
            organization_id=organization_id,
            name=name,
            permissions=permissions,
        )
        created = await self._repo.create(role)

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.CUSTOM_ROLE_CREATED,
            user_id=requested_by,
            organization_id=organization_id,
            resource_type="custom_role",
            resource_id=created.id,
            details={"name": name, "permissions": [p.value for p in permissions]},
        ))
        _log.info("Custom role created: by=%s org=%s name=%s", requested_by, organization_id, name)

        return created
