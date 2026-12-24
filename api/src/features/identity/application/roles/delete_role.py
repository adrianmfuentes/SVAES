from uuid import UUID

from features.identity.application.ports.i_custom_role_repository import ICustomRoleRepository
from shared.domain.exceptions import EntityNotFoundError


class DeleteRole:
    """Elimina un rol personalizado."""

    def __init__(self, custom_role_repository: ICustomRoleRepository) -> None:
        self._repo = custom_role_repository

    async def execute(self, role_id: UUID, requested_by: UUID) -> None:
        role = await self._repo.get_by_id(role_id)
        if not role:
            raise EntityNotFoundError(f"Rol no encontrado: {role_id}")

        await self._repo.delete(role_id)
