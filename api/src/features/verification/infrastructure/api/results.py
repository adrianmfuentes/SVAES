from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Request

from shared.infrastructure.rate_limit import rate_limit_api_key
from shared.domain.enums import Permission
from shared.infrastructure.api_errors import handle_internal_errors
from shared.infrastructure.http.authentication import CurrentUser
from shared.infrastructure.http.authorization import require_permission, require_release_access
from features.verification.application.results.get_verification_history import GetVerificationHistory
from features.verification.application.results.get_verification_result import GetVerificationResult
from features.verification.infrastructure.api.providers import (
    provide_get_verification_history,
    provide_get_verification_result,
)
from shared.infrastructure.http.pagination import Pagination
from shared.infrastructure.http.authentication import API_KEY_ACCESS
from features.verification.infrastructure.api.schemas import (
    VerificationResultResponse,
)

router = APIRouter(tags=["Releases"])

RELEASE_NOT_FOUND = "Release no encontrada"
RELEASE_OR_VERIFICATION_NOT_FOUND = "Release o verificación no encontradas"


@router.get("/api/v1/releases/{id}/results", openapi_extra=API_KEY_ACCESS, response_model=list[VerificationResultResponse])
@rate_limit_api_key()
@handle_internal_errors
async def get_results(
    request: Request,
    id: UUID,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.VIEW_OWN_HISTORY))],
    _: Annotated[None, Depends(require_release_access())],
    get_verification_history: Annotated[GetVerificationHistory, Depends(provide_get_verification_history)],
    page: Annotated[Pagination, Depends()],
):
    """Obtiene el historial paginado de verificaciones de esta release.

    Atributos:
        - id: UUID - ID de la release de la que se quieren obtener las verificaciones.
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - 200 OK con la lista paginada de verificaciones si se encuentran
        - 403 Forbidden si el usuario no tiene acceso
        - 404 Not Found si la release no se encuentra
        - 500 Internal Server Error para cualquier error inesperado
    """
    try:
        results = await get_verification_history.execute(release_id=id, skip=page.skip, limit=page.fetch)
        return page.window(results)
    except HTTPException:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=RELEASE_NOT_FOUND)


@router.get("/api/v1/releases/{id}/results/{rid}", openapi_extra=API_KEY_ACCESS, response_model=VerificationResultResponse)
@rate_limit_api_key()
@handle_internal_errors
async def get_result_detail(
    request: Request,
    id: UUID,
    rid: UUID,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.VIEW_OWN_HISTORY))],
    _: Annotated[None, Depends(require_release_access())],
    get_verification_result: Annotated[GetVerificationResult, Depends(provide_get_verification_result)],
):
    """Obtiene el informe detallado de una verificación individual.

    Atributos:
        - id: UUID - ID de la release a la que pertenece la verificación.
        - rid: UUID - ID de la verificación individual de la que se quieren obtener los detalles.
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - 200 OK con el informe detallado de la verificación si se encuentra exitosamente
        - 403 Forbidden si el usuario no tiene acceso
        - 404 Not Found si la release o la verificación no se encuentran
        - 500 Internal Server Error para cualquier error inesperado
    """
    try:
        result = await get_verification_result.execute(release_id=id, result_id=rid)
        if result is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=RELEASE_OR_VERIFICATION_NOT_FOUND)
        return result
    except HTTPException:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=RELEASE_OR_VERIFICATION_NOT_FOUND)


@router.get("/api/v1/releases/{id}/verifications/{verification_id}", openapi_extra=API_KEY_ACCESS, response_model=VerificationResultResponse)
@rate_limit_api_key()
@handle_internal_errors
async def get_verification_detail(
    request: Request,
    id: UUID,
    verification_id: UUID,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.VIEW_OWN_HISTORY))],
    _: Annotated[None, Depends(require_release_access())],
    get_verification_result: Annotated[GetVerificationResult, Depends(provide_get_verification_result)],
):
    """Obtiene el informe detallado de una verificación individual.

    Atributos:
        - id: ID de la release a la que pertenece la verificación.
        - verification_id: ID de la verificación individual de la que se quieren obtener los detalles.
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - 200 OK con el informe detallado de la verificación si se encuentra exitosamente
        - 403 Forbidden si el usuario no tiene acceso
        - 404 Not Found si la release o la verificación no se encuentran
        - 500 Internal Server Error para cualquier otro error inesperado
    """
    try:
        result = await get_verification_result.execute(release_id=id, result_id=verification_id)
        if result is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=RELEASE_OR_VERIFICATION_NOT_FOUND)
        return result
    except HTTPException:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=RELEASE_OR_VERIFICATION_NOT_FOUND)
