from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from features.verification.application.ports.i_verification_service import IVerificationService
from features.verification.infrastructure.api.providers import get_verification_service
from shared.domain.enums import Permission
from shared.infrastructure.api_errors import handle_internal_errors
from shared.infrastructure.http.authentication import CurrentUser
from shared.infrastructure.http.authorization import require_permission, require_release_access

router = APIRouter(tags=["Releases"])

RELEASE_NOT_FOUND = "Release no encontrada"
RELEASE_OR_VERIFICATION_NOT_FOUND = "Release o verificación no encontradas"


@router.get("/api/v1/releases/{id}/results")
@handle_internal_errors
async def get_results(
    id: UUID,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.VIEW_OWN_HISTORY))],
    _: Annotated[None, Depends(require_release_access())],
    service: Annotated[IVerificationService, Depends(get_verification_service)],
):
    """Obtiene el historial paginado de verificaciones de esta release.

    Atributos:
        - id: UUID - ID de la release de la que se quieren obtener las verificaciones.
        - current_user: Usuario autenticado con permisos del token JWT.
        - service: Instancia del servicio de verificaciones (inyección de dependencias).

    Retorna:
        - 200 OK con la lista paginada de verificaciones si se encuentran
        - 403 Forbidden si el usuario no tiene acceso
        - 404 Not Found si la release no se encuentra
        - 500 Internal Server Error para cualquier error inesperado
    """
    try:
        results = await service.get_verification_history(release_id=id)
        return results
    except HTTPException:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=RELEASE_NOT_FOUND)


@router.get("/api/v1/releases/{id}/results/{rid}")
@handle_internal_errors
async def get_result_detail(
    id: UUID,
    rid: UUID,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.VIEW_OWN_HISTORY))],
    _: Annotated[None, Depends(require_release_access())],
    service: Annotated[IVerificationService, Depends(get_verification_service)],
):
    """Obtiene el informe detallado de una verificación individual.

    Atributos:
        - id: UUID - ID de la release a la que pertenece la verificación.
        - rid: UUID - ID de la verificación individual de la que se quieren obtener los detalles.
        - current_user: Usuario autenticado con permisos del token JWT.
        - service: Instancia del servicio de verificaciones (inyección de dependencias).

    Retorna:
        - 200 OK con el informe detallado de la verificación si se encuentra exitosamente
        - 403 Forbidden si el usuario no tiene acceso
        - 404 Not Found si la release o la verificación no se encuentran
        - 500 Internal Server Error para cualquier error inesperado
    """
    try:
        result = await service.get_verification_result(release_id=id, result_id=rid)
        return result
    except HTTPException:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=RELEASE_OR_VERIFICATION_NOT_FOUND)


@router.get("/api/v1/releases/{id}/verifications/{verification_id}")
@handle_internal_errors
async def get_verification_detail(
    id: UUID,
    verification_id: UUID,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.VIEW_OWN_HISTORY))],
    _: Annotated[None, Depends(require_release_access())],
    service: Annotated[IVerificationService, Depends(get_verification_service)],
):
    """Obtiene el informe detallado de una verificación individual.

    Atributos:
        - id: ID de la release a la que pertenece la verificación.
        - verification_id: ID de la verificación individual de la que se quieren obtener los detalles.
        - current_user: Usuario autenticado con permisos del token JWT.
        - service: Instancia del servicio de verificaciones (inyección de dependencias).

    Retorna:
        - 200 OK con el informe detallado de la verificación si se encuentra exitosamente
        - 403 Forbidden si el usuario no tiene acceso
        - 404 Not Found si la release o la verificación no se encuentran
        - 500 Internal Server Error para cualquier otro error inesperado
    """
    try:
        result = await service.get_verification_result(release_id=id, result_id=verification_id)
        return result
    except HTTPException:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=RELEASE_OR_VERIFICATION_NOT_FOUND)
