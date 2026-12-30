from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Request
from typing import Annotated
from starlette.responses import Response
from features.projects_releases.application.ports.i_connector_gateway import IArtifactRefVerifier
from shared.infrastructure.rate_limit import rate_limit_api_key
from shared.infrastructure.http.authentication import CurrentUser
from shared.infrastructure.http.authorization import require_permission, require_release_access
from shared.domain.enums import Permission
from shared.domain.exceptions import ValidationError
from shared.infrastructure.api_errors import ERROR_INTERNO, handle_internal_errors
from .releases_schemas import ArtifactCreateRequest, RELEASE_NOT_FOUND
from features.projects_releases.application.artifacts.add_artifact import AddArtifact
from features.projects_releases.application.releases.get_release import GetRelease
from features.projects_releases.application.artifacts.list_artifacts import ListArtifacts
from features.projects_releases.application.artifacts.remove_artifact import RemoveArtifact
from features.projects_releases.infrastructure.api.providers import (
    get_artifact_ref_verifier,
    provide_add_artifact,
    provide_get_release,
    provide_list_artifacts,
    provide_remove_artifact,
)
from shared.infrastructure.http.pagination import Pagination
from shared.infrastructure.http.authentication import API_KEY_ACCESS
from features.projects_releases.infrastructure.api.schemas import (
    ArtifactAddedResponse,
    ArtifactResponse,
)


router = APIRouter(tags=["Releases"])


@router.get("/api/v1/releases/{id}/artifacts", openapi_extra=API_KEY_ACCESS, response_model=list[ArtifactResponse])
@rate_limit_api_key()
@handle_internal_errors
async def list_artifacts(
    request: Request,
    id: UUID,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.VIEW_ORG_PROJECTS))],
    _: Annotated[None, Depends(require_release_access())],
    use_case: Annotated[ListArtifacts, Depends(provide_list_artifacts)],
    page: Annotated[Pagination, Depends()],
):
    """Lista todos los artefactos asociados a una release específica por su ID.

    Atributos:
        - id: ID de la release de la que se quieren listar los artefactos.
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - 200 OK con la lista de artefactos si se encuentran exitosamente
        - 403 Forbidden si el usuario no tiene acceso a la release
        - 404 Not Found si la release no se encuentra
        - 500 Internal Server Error para cualquier otro error inesperado
    """
    try:
        artifacts = await use_case.execute(release_id=id, skip=page.skip, limit=page.fetch)
        return page.window(artifacts)
    except HTTPException:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=RELEASE_NOT_FOUND)


@router.post("/api/v1/releases/{id}/artifacts", status_code=status.HTTP_201_CREATED, openapi_extra=API_KEY_ACCESS, response_model=ArtifactAddedResponse)
@rate_limit_api_key()
async def add_artifact(
    request: Request,
    id: UUID,
    payload: ArtifactCreateRequest,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.UPDATE_OWN_RELEASES))],
    _: Annotated[None, Depends(require_release_access())],
    use_case: Annotated[AddArtifact, Depends(provide_add_artifact)],
    connector_service: Annotated[IArtifactRefVerifier, Depends(get_artifact_ref_verifier)],
    get_release: Annotated[GetRelease, Depends(provide_get_release)],
):
    """Agrega un nuevo artefacto a una release específica por su ID.

    Atributos:
        - id: ID de la release a la que se quiere agregar el artefacto.
        - payload: Datos del artefacto a agregar (tipo, conector, referencia externa
            y descripción).
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - 201 Created con el ID del artefacto creado si se agrega exitosamente
        - 403 Forbidden si el usuario no tiene acceso a la release
        - 404 Not Found si la release no se encuentra
        - 422 Unprocessable Entity si los datos de entrada no son válidos
        - 500 Internal Server Error para cualquier otro error inesperado
    """
    try:
        release = await get_release.execute(id)
        if not release:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=RELEASE_NOT_FOUND)
        await connector_service.verify_artifact_ref(
            connector_id=payload.connector_instance_id,
            external_ref=payload.external_ref,
            organization_id=release.organization_id,
        )
        artifact = await use_case.execute(
            release_id=id,
            connector_instance_id=payload.connector_instance_id,
            connector_implementation=payload.connector_implementation,
            artifact_type=payload.artifact_type,
            external_ref=payload.external_ref,
            description=payload.description,
            metadata=payload.metadata,
        )
        return {"id": artifact.id}
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e))
    except HTTPException:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=RELEASE_NOT_FOUND)
    except Exception:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=ERROR_INTERNO)


@router.delete("/api/v1/releases/{id}/artifacts/{artifact_id}", status_code=status.HTTP_204_NO_CONTENT, openapi_extra=API_KEY_ACCESS)
@rate_limit_api_key()
@handle_internal_errors
async def remove_artifact(
    request: Request,
    id: UUID,
    artifact_id: UUID,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.UPDATE_OWN_RELEASES))],
    _: Annotated[None, Depends(require_release_access())],
    use_case: Annotated[RemoveArtifact, Depends(provide_remove_artifact)],
):
    """Elimina un artefacto específico de una release por sus IDs.

    Atributos:
        - id: ID de la release de la que se quiere eliminar el artefacto.
        - artifact_id: ID del artefacto a eliminar.
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - 204 No Content si se elimina exitosamente
        - 403 Forbidden si el usuario no tiene acceso a la release
        - 404 Not Found si la release o el artefacto no se encuentran
        - 500 Internal Server Error para cualquier otro error inesperado
    """
    try:
        await use_case.execute(release_id=id, artifact_id=artifact_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e))
    except HTTPException:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=RELEASE_NOT_FOUND)
