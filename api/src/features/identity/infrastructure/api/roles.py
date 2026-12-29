from typing import Annotated, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from shared.infrastructure.http.authentication import CurrentUser
from shared.infrastructure.http.authorization import (
    require_permission,
    require_custom_role_access,
    require_org_access,
)
from shared.domain.enums import Permission
from shared.domain.exceptions import EntityNotFoundError, DuplicateEntityError
from shared.infrastructure.api_errors import handle_internal_errors
from features.identity.application.roles.create_role import CreateRole
from features.identity.application.roles.delete_role import DeleteRole
from features.identity.application.roles.list_roles import ListRoles
from features.identity.application.roles.update_role import UpdateRole
from features.identity.infrastructure.api.providers import (
    provide_create_role,
    provide_delete_role,
    provide_list_roles,
    provide_update_role,
)
from shared.infrastructure.http.pagination import Pagination
from features.identity.infrastructure.api.schemas import (
    RoleResponse,
    RoleStateResponse,
)

router = APIRouter(tags=["Custom Roles"])

class PermissionItem(str):
    pass

class CustomRoleCreateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: str = Field(..., min_length=1, max_length=100)
    permissions: list[str] = Field(..., min_length=1)

class CustomRoleUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    permissions: Optional[list[str]] = Field(None)
    is_active: Optional[bool] = None


@router.get("/api/v1/organizations/{org_id}/roles", response_model=list[RoleStateResponse])
@handle_internal_errors
async def list_custom_roles(
    org_id: UUID,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.MANAGE_ROLES))],
    _: Annotated[CurrentUser, Depends(require_org_access())],
    list_roles: Annotated[ListRoles, Depends(provide_list_roles)],
    page: Annotated[Pagination, Depends()],
):
    """Lista los roles personalizados de una organización.

    Atributos:
        - org_id: UUID - El ID de la organización.
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - Lista de roles personalizados con sus permisos.
        - 403 Forbidden si el usuario no tiene acceso.
        - 500 Internal Server Error para cualquier error inesperado.
    """
    roles = await list_roles.execute(organization_id=org_id, skip=page.skip, limit=page.fetch)
    return page.window([
        {
            "id": str(r.id),
            "name": r.name,
            "permissions": [p.value for p in r.permissions],
            "is_active": r.is_active,
        }
        for r in roles
    ])


@router.post("/api/v1/organizations/{org_id}/roles", status_code=status.HTTP_201_CREATED, response_model=RoleResponse)
@handle_internal_errors
async def create_custom_role(
    org_id: UUID,
    payload: CustomRoleCreateRequest,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.MANAGE_ROLES))],
    _: Annotated[CurrentUser, Depends(require_org_access())],
    create_role: Annotated[CreateRole, Depends(provide_create_role)],
):
    """Crea un rol personalizado dentro de una organización.

    Los roles personalizados permiten definir combinaciones específicas de permisos
    que pueden asignarse a usuarios dentro de una organización.

    Atributos:
        - org_id: UUID - El ID de la organización.
        - payload: Datos del rol a crear (nombre y lista de permisos).
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - El rol personalizado creado con sus permisos.
        - 403 Forbidden si el usuario no tiene acceso.
        - 409 Conflict si ya existe un rol con ese nombre.
        - 500 Internal Server Error para cualquier error inesperado.
    """
    try:
        role = await create_role.execute(
            organization_id=org_id,
            name=payload.name,
            permissions=[Permission(p) for p in payload.permissions],
            requested_by=current_user.user_id,
        )
        return {
            "id": str(role.id),
            "name": role.name,
            "permissions": [p.value for p in role.permissions],
        }
    except DuplicateEntityError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e))


@router.patch("/api/v1/roles/{role_id}", response_model=RoleStateResponse)
@handle_internal_errors
async def update_custom_role(
    role_id: UUID,
    payload: CustomRoleUpdateRequest,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.MANAGE_ROLES))],
    _: Annotated[None, Depends(require_custom_role_access())],
    update_role: Annotated[UpdateRole, Depends(provide_update_role)],
):
    """Actualiza un rol personalizado existente.

    Atributos:
        - role_id: UUID - El ID del rol a actualizar.
        - payload: Datos actualizados del rol.
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - El rol personalizado actualizado.
        - 403 Forbidden si el usuario no tiene acceso.
        - 404 Not Found si el rol no existe.
        - 500 Internal Server Error para cualquier error inesperado.
    """
    try:
        role = await update_role.execute(
            role_id=role_id,
            name=payload.name,
            permissions=[Permission(p) for p in payload.permissions] if payload.permissions else None,
            is_active=payload.is_active,
        )
        return {
            "id": str(role.id),
            "name": role.name,
            "permissions": [p.value for p in role.permissions],
            "is_active": role.is_active,
        }
    except EntityNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except DuplicateEntityError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e))


@router.delete("/api/v1/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
@handle_internal_errors
async def delete_custom_role(
    role_id: UUID,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.MANAGE_ROLES))],
    _: Annotated[None, Depends(require_custom_role_access())],
    delete_role: Annotated[DeleteRole, Depends(provide_delete_role)],
):
    """Elimina un rol personalizado.

    Los usuarios que tengan este rol asignado conservarán sus permisos base
    pero perderán los permisos específicos del rol eliminado.

    Atributos:
        - role_id: UUID - El ID del rol a eliminar.
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - 204 No Content si el rol fue eliminado correctamente.
        - 403 Forbidden si el usuario no tiene acceso.
        - 404 Not Found si el rol no existe.
        - 500 Internal Server Error para cualquier error inesperado.
    """
    try:
        await delete_role.execute(role_id=role_id, requested_by=current_user.user_id)
    except EntityNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
