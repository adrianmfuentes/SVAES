from typing import Optional, List
from uuid import UUID

from features.identity.application.ports.i_custom_role_repository import ICustomRoleRepository
from features.identity.domain.custom_role import CustomRole
from shared.domain.enums import Permission
from shared.domain.exceptions import EntityNotFoundError, ValidationError


class UpdateRole:
    """Modifica un rol personalizado."""

    def __init__(self, custom_role_repository: ICustomRoleRepository) -> None:
        self._repo = custom_role_repository

    async def execute(
        self,
        role_id: UUID,
        name: Optional[str] = None,
        permissions: Optional[List[Permission]] = None,
        is_active: Optional[bool] = None,
        requested_by: Optional[UUID] = None,
    ) -> CustomRole:
        role = await self._repo.get_by_id(role_id)
        if not role:
            raise EntityNotFoundError(f"Rol no encontrado: {role_id}")

        if name:
            role.name = name

        if permissions is not None:
            if not permissions:
                raise ValidationError("El rol debe tener al menos un permiso")
            role.permissions = permissions

        if is_active is not None:
            role.is_active = is_active

        return await self._repo.update(role)
