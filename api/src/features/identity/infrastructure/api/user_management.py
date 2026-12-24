import logging
from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from features.identity.application.ports.i_user_membership_repository import IUserMembershipRepository
from shared.infrastructure.http.authentication import CurrentUser
from shared.infrastructure.http.authorization import require_permission, require_role, require_org_access
from shared.infrastructure.smtp_mailer import email_service
from shared.domain.enums import UserRole, Permission
from shared.domain.exceptions import ValidationError
from features.identity.application.users.activate_user import ActivateUser
from features.identity.application.users.create_user import CreateUser
from features.identity.application.users.deactivate_user import DeactivateUser
from features.identity.application.users.invite_user import InviteUser
from features.identity.application.users.list_all_users import ListAllUsers
from features.identity.application.users.list_organization_users import ListOrganizationUsers
from features.identity.application.users.remove_user_from_organization import RemoveUserFromOrganization
from features.identity.application.users.update_global_role import UpdateGlobalRole
from features.identity.application.users.update_user_role import UpdateUserRole
from features.identity.infrastructure.api.providers import (
    get_user_membership_repository,
    provide_activate_user,
    provide_create_user,
    provide_deactivate_user,
    provide_invite_user,
    provide_list_all_users,
    provide_list_organization_users,
    provide_remove_user_from_organization,
    provide_update_global_role,
    provide_update_user_role,
)


router = APIRouter(tags=["Users"])


_log = logging.getLogger(__name__)


class UserInviteRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    email: str = Field(..., min_length=1, max_length=255)
    role: UserRole = Field(default=UserRole.U2)


class UserRoleUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    role: UserRole


class AdminUserCreateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    email: str = Field(..., min_length=1, max_length=255)
    display_name: str = Field(..., min_length=1, max_length=100)
    password: str = Field(..., min_length=8, max_length=255)
    role: UserRole = Field(default=UserRole.U2)


class AdminRoleUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    role: UserRole


@router.get("/api/v1/organizations/{org_id}/users")
async def list_organization_users(
    org_id: UUID,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.MANAGE_ROLES))],
    use_case: Annotated[ListOrganizationUsers, Depends(provide_list_organization_users)],
    membership_repo: Annotated[IUserMembershipRepository, Depends(get_user_membership_repository)],
    skip: int = 0,
    limit: int = 50,
):
    """Lista los usuarios de una organización.

    Solo accesible por usuarios con rol MANAGER o superior que pertenezcan a la organización.

    Atributos:
        - org_id: UUID - El ID de la organización.
        - skip: int - Número de registros a omitir para paginación.
        - limit: int - Número máximo de registros a retornar.
        - current_user: Usuario autenticado con permisos del token JWT.
        - service: Servicio de usuarios inyectado mediante dependencias.

    Retorna:
        - Lista de usuarios con su id, email, display_name y role.
        - 403 Forbidden si el usuario no tiene acceso a la organización.
        - 500 Internal Server Error para cualquier otro error inesperado.
    """
    if current_user.role != UserRole.U3 and current_user.organization_id != org_id:
        is_member = bool(await membership_repo.get(current_user.user_id, org_id))
        if not is_member:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No tienes acceso a esta organización")
    users = await use_case.execute(organization_id=org_id, skip=skip, limit=limit)
    return [
        {
            "id": str(u.id),
            "email": u.email,
            "display_name": u.display_name,
            "role": u.role.value,
            "is_active": u.is_active,
        }
        for u in users
    ]


@router.post("/api/v1/organizations/{org_id}/users/invite", status_code=status.HTTP_201_CREATED)
async def invite_user(
    org_id: UUID,
    payload: UserInviteRequest,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.INVITE_USERS))],
    _: Annotated[CurrentUser, Depends(require_org_access())],
    use_case: Annotated[InviteUser, Depends(provide_invite_user)],
):
    """Invita a un usuario a unirse a una organización.

    Solo accesible por usuarios con rol MANAGER o superior. El usuario recibe
    un email con un enlace para completar su registro.

    Atributos:
        - org_id: UUID - El ID de la organización.
        - payload: Datos del usuario a invitar (email y rol).
        - current_user: Usuario autenticado con permisos del token JWT.
        - service: Servicio de usuarios inyectado mediante dependencias.

    Retorna:
        - Mensaje de éxito con el email del usuario invitado.
        - 403 Forbidden si el usuario no tiene permisos.
        - 409 Conflict si el email ya está registrado.
        - 500 Internal Server Error para cualquier otro error inesperado.
    """
    try:
        user = await use_case.execute(
            organization_id=org_id,
            email=payload.email,
            role=payload.role,
            requested_by=current_user.user_id,
        )
        # Un usuario ya activo que se une a una organización adicional conserva su
        # cuenta activa y no recibe un nuevo activation_token; solo se envía el
        # correo de activación cuando de verdad hay uno pendiente.
        if user.activation_token is not None:
            try:
                await email_service.send_activation_email(
                    to_email=user.email,
                    to_name=user.display_name,
                    token=user.activation_token,
                )
            except Exception:
                _log.warning("Activation email failed for invited user %s", user.email)
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    return {
        "id": str(user.id),
        "email": user.email,
        "role": user.role.value,
        "message": "Usuario invitado correctamente a la organización",
    }


@router.patch("/api/v1/organizations/{org_id}/users/{user_id}/role")
async def update_user_role(
    org_id: UUID,
    user_id: UUID,
    payload: UserRoleUpdateRequest,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.MANAGE_ROLES))],
    _: Annotated[CurrentUser, Depends(require_org_access())],
    use_case: Annotated[UpdateUserRole, Depends(provide_update_user_role)],
):
    """Actualiza el rol de un usuario dentro de una organización.

    Solo accesible por usuarios con rol MANAGER o superior.

    Atributos:
        - org_id: UUID - El ID de la organización.
        - user_id: UUID - El ID del usuario cuyo rol se actualizará.
        - payload: Nuevo rol para el usuario.
        - current_user: Usuario autenticado con permisos del token JWT.
        - service: Servicio de usuarios inyectado mediante dependencias.

    Retorna:
        - Usuario actualizado con su nuevo rol.
        - 403 Forbidden si el usuario no tiene permisos o intenta cambiar el rol del Owner.
        - 404 Not Found si el usuario no existe.
        - 500 Internal Server Error para cualquier otro error inesperado.
    """
    try:
        user = await use_case.execute(
            user_id=user_id,
            organization_id=org_id,
            new_role=payload.role,
            requested_by=current_user.user_id,
        )
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    return {
        "id": str(user.id),
        "email": user.email,
        "role": user.role.value,
    }


@router.delete("/api/v1/organizations/{org_id}/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_user_from_org(
    org_id: UUID,
    user_id: UUID,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.MANAGE_ROLES))],
    _: Annotated[CurrentUser, Depends(require_org_access())],
    remove_user_from_organization: Annotated[RemoveUserFromOrganization, Depends(provide_remove_user_from_organization)],
):
    """Elimina a un usuario de una organización.

    El usuario podrá seguir usando el sistema pero perderá acceso a la organización.
    No es posible eliminar al Owner de la organización.

    Atributos:
        - org_id: UUID - El ID de la organización.
        - user_id: UUID - El ID del usuario a eliminar.
        - current_user: Usuario autenticado con permisos del token JWT.
        - service: Servicio de usuarios inyectado mediante dependencias.

    Retorna:
        - 204 No Content si el usuario fue eliminado correctamente.
        - 403 Forbidden si el usuario no tiene permisos o es el Owner.
        - 404 Not Found si el usuario no existe.
        - 500 Internal Server Error para cualquier error inesperado.
    """
    try:
        await remove_user_from_organization.execute(
            user_id=user_id,
            organization_id=org_id,
            requested_by=current_user.user_id,
        )
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))


@router.post("/api/v1/admin/users", status_code=status.HTTP_201_CREATED)
async def admin_create_user(
    payload: AdminUserCreateRequest,
    current_user: Annotated[CurrentUser, Depends(require_role(UserRole.U3))],
    create_user: Annotated[CreateUser, Depends(provide_create_user)],
):
    """Crea un nuevo usuario en el sistema (solo U3).

    Atributos:
        - payload: Datos del usuario a crear.
        - current_user: Usuario autenticado con rol U3.
        - service: Servicio de usuarios inyectado mediante dependencias.

    Retorna:
        - 201 Created con la información del usuario creado.
        - 403 Forbidden si el usuario no es U3.
        - 409 Conflict si el email ya existe.
        - 500 Internal Server Error para cualquier error inesperado.
    """
    try:
        user = await create_user.execute(
            email=payload.email,
            display_name=payload.display_name,
            password=payload.password,
            role=payload.role,
        )
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    return {
        "id": str(user.id),
        "email": user.email,
        "display_name": user.display_name,
        "role": user.role.value,
    }


@router.patch("/api/v1/admin/users/{user_id}/activate")
async def admin_activate_user(
    user_id: UUID,
    current_user: Annotated[CurrentUser, Depends(require_role(UserRole.U3))],
    activate_user: Annotated[ActivateUser, Depends(provide_activate_user)],
):
    """Activa una cuenta de usuario (solo U3).

    Atributos:
        - user_id: UUID - El ID del usuario a activar.
        - current_user: Usuario autenticado con rol U3.
        - service: Servicio de usuarios inyectado mediante dependencias.

    Retorna:
        - 200 OK con el usuario activado.
        - 403 Forbidden si el usuario no es U3.
        - 404 Not Found si el usuario no existe.
        - 500 Internal Server Error para cualquier error inesperado.
    """
    user = await activate_user.execute(user_id=user_id)
    return {
        "id": str(user.id),
        "email": user.email,
        "is_active": user.is_active,
    }


@router.patch("/api/v1/admin/users/{user_id}/deactivate")
async def admin_deactivate_user(
    user_id: UUID,
    current_user: Annotated[CurrentUser, Depends(require_role(UserRole.U3))],
    deactivate_user: Annotated[DeactivateUser, Depends(provide_deactivate_user)],
):
    """Desactiva una cuenta de usuario (solo U3).

    Atributos:
        - user_id: UUID - El ID del usuario a desactivar.
        - current_user: Usuario autenticado con rol U3.
        - service: Servicio de usuarios inyectado mediante dependencias.

    Retorna:
        - 200 OK con el usuario desactivado.
        - 403 Forbidden si el usuario no es U3 o intenta desactivarse a sí mismo.
        - 404 Not Found si el usuario no existe.
        - 500 Internal Server Error para cualquier error inesperado.
    """
    try:
        user = await deactivate_user.execute(user_id=user_id, requested_by=current_user.user_id)
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    return {
        "id": str(user.id),
        "email": user.email,
        "is_active": user.is_active,
    }


@router.patch("/api/v1/admin/users/{user_id}/role")
async def admin_update_global_role(
    user_id: UUID,
    payload: AdminRoleUpdateRequest,
    current_user: Annotated[CurrentUser, Depends(require_role(UserRole.U3))],
    update_global_role: Annotated[UpdateGlobalRole, Depends(provide_update_global_role)],
):
    """Actualiza el rol global de un usuario (solo U3).

    Atributos:
        - user_id: UUID - El ID del usuario cuyo rol se actualizará.
        - payload: Nuevo rol global para el usuario.
        - current_user: Usuario autenticado con rol U3.
        - service: Servicio de usuarios inyectado mediante dependencias.

    Retorna:
        - 200 OK con el usuario actualizado.
        - 403 Forbidden si el usuario no es U3 o intenta cambiar su propio rol.
        - 404 Not Found si el usuario no existe.
        - 500 Internal Server Error para cualquier error inesperado.
    """
    try:
        user = await update_global_role.execute(
            user_id=user_id,
            new_role=payload.role,
            requested_by=current_user.user_id,
        )
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    return {
        "id": str(user.id),
        "email": user.email,
        "role": user.role.value,
    }


@router.get("/api/v1/admin/users")
async def admin_list_users(
    current_user: Annotated[CurrentUser, Depends(require_role(UserRole.U3))],
    list_all_users: Annotated[ListAllUsers, Depends(provide_list_all_users)],
    skip: int = 0,
    limit: int = 50,
    is_active: bool | None = None,
    role: UserRole | None = None,
):
    """Lista todos los usuarios del sistema con filtros (solo U3).

    Atributos:
        - skip: int - Número de registros a omitir para paginación.
        - limit: int - Número máximo de registros a retornar.
        - is_active: bool - Filtrar por estado de activación.
        - role: UserRole - Filtrar por rol global.
        - current_user: Usuario autenticado con rol U3.
        - service: Servicio de usuarios inyectado mediante dependencias.

    Retorna:
        - Lista de usuarios con su información.
        - 403 Forbidden si el usuario no es U3.
        - 500 Internal Server Error para cualquier error inesperado.
    """
    users = await list_all_users.execute(
        skip=skip,
        limit=limit,
        is_active=is_active,
        role=role,
    )
    return [
        {
            "id": str(u.id),
            "email": u.email,
            "display_name": u.display_name,
            "role": u.role.value,
            "is_active": u.is_active,
        }
        for u in users
    ]
