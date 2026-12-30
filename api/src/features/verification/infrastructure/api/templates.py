from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from typing import Annotated, Optional
from shared.infrastructure.http.authentication import get_current_user, CurrentUser
from shared.infrastructure.http.authorization import require_permission
from shared.domain.enums import UserRole, Permission
from shared.domain.exceptions import EntityNotFoundError, ValidationError
from shared.infrastructure.api_errors import ERROR_INTERNO, ERROR_PLANTILLA_NO_ENCONTRADA, ERROR_SIN_ACCESO_PLANTILLA
from features.verification.application.templates.archive_template import ArchiveTemplate
from features.verification.application.templates.clone_template import CloneTemplate
from features.verification.application.templates.create_template import CreateTemplate
from features.verification.application.templates.get_template import GetTemplate
from features.verification.application.templates.list_templates import ListTemplates
from features.verification.application.templates.update_template import UpdateTemplate
from features.verification.infrastructure.api.providers import (
    provide_archive_template,
    provide_clone_template,
    provide_create_template,
    provide_get_template,
    provide_list_templates,
    provide_update_template,
)
from shared.infrastructure.http.pagination import Pagination
from shared.infrastructure.http.schemas import MessageResponse, NamedResponse
from features.verification.infrastructure.api.schemas import (
    TemplateResponse,
)

router = APIRouter(tags=["Templates"])


class TemplateCreateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: str = Field(..., min_length=1, max_length=100)
    description: str = Field(default="", max_length=500)
    profile_id: UUID
    project_name_template: Optional[str] = None


class TemplateUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    is_archived: Optional[bool] = None


class TemplateCloneRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: str = Field(..., min_length=1, max_length=100)
    target_organization_id: UUID


@router.post("/api/v1/templates", status_code=status.HTTP_201_CREATED, response_model=NamedResponse)
async def create_template(
    payload: TemplateCreateRequest,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.MANAGE_PROFILES))],
    use_case: Annotated[CreateTemplate, Depends(provide_create_template)],
):
    """Crea una nueva plantilla de release.

    Atributos:
        - payload: Datos de la plantilla a crear (nombre, descripción, profile_id).
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - 201 Created con el ID de la plantilla creada.
        - 403 Forbidden si el usuario no tiene permisos.
        - 500 Internal Server Error para cualquier error inesperado.
    """
    try:
        if current_user.organization_id is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Se requiere organizacion")
        template = await use_case.execute(
            name=payload.name,
            description=payload.description,
            profile_id=payload.profile_id,
            created_by=current_user.user_id,
            organization_id=current_user.organization_id,
            project_name_template=payload.project_name_template,
        )
        return {"id": str(template.id), "name": template.name}
    except HTTPException:
        raise
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except Exception:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=ERROR_INTERNO)


@router.get("/api/v1/templates", response_model=list[TemplateResponse])
async def list_templates(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    use_case: Annotated[ListTemplates, Depends(provide_list_templates)],
    page: Annotated[Pagination, Depends()],
    include_archived: bool = False,
):
    """Lista las plantillas de release accesibles por el usuario.

    Atributos:
        - skip: int - Número de registros a omitir para paginación.
        - limit: int - Número máximo de registros a retornar.
        - include_archived: bool - Incluir plantillas archivadas.
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - Lista de plantillas con su información.
        - 500 Internal Server Error para cualquier error inesperado.
    """
    try:
        if current_user.organization_id is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Se requiere organizacion")
        templates = await use_case.execute(
            organization_id=current_user.organization_id,
            skip=page.skip,
            limit=page.fetch,
            include_archived=include_archived,
        )
        return page.window(templates)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=ERROR_INTERNO)


@router.get("/api/v1/templates/{template_id}", response_model=TemplateResponse)
async def get_template(
    template_id: UUID,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    use_case: Annotated[GetTemplate, Depends(provide_get_template)],
):
    """Obtiene los detalles de una plantilla específica.

    Atributos:
        - template_id: UUID - El ID de la plantilla.
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - Detalles de la plantilla.
        - 403 Forbidden si el usuario no pertenece a la organización de la plantilla.
        - 404 Not Found si la plantilla no existe.
        - 500 Internal Server Error para cualquier error inesperado.
    """
    try:
        template = await use_case.execute(template_id=template_id)
        if not template:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=ERROR_PLANTILLA_NO_ENCONTRADA)
        if current_user.role != UserRole.U3 and current_user.organization_id != template.organization_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=ERROR_SIN_ACCESO_PLANTILLA)
        return template
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=ERROR_INTERNO)


@router.patch("/api/v1/templates/{template_id}", response_model=TemplateResponse)
async def update_template(
    template_id: UUID,
    payload: TemplateUpdateRequest,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.MANAGE_PROFILES))],
    get_template: Annotated[GetTemplate, Depends(provide_get_template)],
    update_template_use_case: Annotated[UpdateTemplate, Depends(provide_update_template)],
):
    """Actualiza una plantilla de release.

    Atributos:
        - template_id: UUID - El ID de la plantilla a actualizar.
        - payload: Datos actualizados de la plantilla.
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - 200 OK con la plantilla actualizada.
        - 403 Forbidden si el usuario no pertenece a la organización de la plantilla.
        - 404 Not Found si la plantilla no existe.
        - 500 Internal Server Error para cualquier error inesperado.
    """
    try:
        existing = await get_template.execute(template_id=template_id)
        if not existing:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=ERROR_PLANTILLA_NO_ENCONTRADA)
        if current_user.role != UserRole.U3 and current_user.organization_id != existing.organization_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=ERROR_SIN_ACCESO_PLANTILLA)
        template = await update_template_use_case.execute(
            template_id=template_id,
            name=payload.name,
            description=payload.description,
            is_archived=payload.is_archived,
        )
        return template
    except HTTPException:
        raise
    except EntityNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=ERROR_INTERNO)


@router.post("/api/v1/templates/{template_id}/archive", status_code=status.HTTP_200_OK, response_model=MessageResponse)
async def archive_template(
    template_id: UUID,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.MANAGE_PROFILES))],
    get_template: Annotated[GetTemplate, Depends(provide_get_template)],
    archive_template_use_case: Annotated[ArchiveTemplate, Depends(provide_archive_template)],
):
    """Archiva una plantilla de release.

    Atributos:
        - template_id: UUID - El ID de la plantilla a archivar.
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - 200 OK con mensaje de éxito.
        - 403 Forbidden si el usuario no pertenece a la organización de la plantilla.
        - 404 Not Found si la plantilla no existe.
        - 500 Internal Server Error para cualquier error inesperado.
    """
    try:
        existing = await get_template.execute(template_id=template_id)
        if not existing:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=ERROR_PLANTILLA_NO_ENCONTRADA)
        if current_user.role != UserRole.U3 and current_user.organization_id != existing.organization_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=ERROR_SIN_ACCESO_PLANTILLA)
        await archive_template_use_case.execute(template_id=template_id)
        return {"message": "Plantilla archivada con éxito"}
    except HTTPException:
        raise
    except EntityNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=ERROR_INTERNO)


@router.post("/api/v1/templates/{template_id}/clone", status_code=status.HTTP_201_CREATED, response_model=NamedResponse)
async def clone_template(
    template_id: UUID,
    payload: TemplateCloneRequest,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.MANAGE_PROFILES))],
    get_template: Annotated[GetTemplate, Depends(provide_get_template)],
    clone_template_use_case: Annotated[CloneTemplate, Depends(provide_clone_template)],
):
    """Clona una plantilla de release a otra organización.

    Atributos:
        - template_id: UUID - El ID de la plantilla a clonar.
        - payload: Datos para la clonación (nombre destino, organización destino).
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - 201 Created con el ID de la nueva plantilla clonada.
        - 403 Forbidden si el usuario no tiene acceso a la plantilla origen o a la organización destino.
        - 404 Not Found si la plantilla no existe.
        - 500 Internal Server Error para cualquier error inesperado.
    """
    try:
        existing = await get_template.execute(template_id=template_id)
        if not existing:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=ERROR_PLANTILLA_NO_ENCONTRADA)
        if current_user.role != UserRole.U3 and current_user.organization_id != existing.organization_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=ERROR_SIN_ACCESO_PLANTILLA)
        if current_user.role != UserRole.U3 and current_user.organization_id != payload.target_organization_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No tienes acceso a la organización destino")
        new_template = await clone_template_use_case.execute(
            template_id=template_id,
            new_name=payload.name,
            target_organization_id=payload.target_organization_id,
            requested_by=current_user.user_id,
        )
        return {"id": str(new_template.id), "name": new_template.name}
    except HTTPException:
        raise
    except EntityNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except Exception:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=ERROR_INTERNO)