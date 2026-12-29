from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Request

from shared.infrastructure.rate_limit import rate_limit_api_key
from shared.domain.enums import Permission, ReleaseStatus
from shared.domain.exceptions import ValidationError
from shared.infrastructure.api_errors import handle_internal_errors
from shared.infrastructure.http.authentication import CurrentUser
from shared.infrastructure.http.authorization import require_permission, require_release_access
from features.verification.application.execution.cancel_verification import CancelVerification
from features.verification.application.execution.launch_verification import LaunchVerification
from features.verification.infrastructure.api.providers import (
    provide_cancel_verification,
    provide_launch_verification,
)
from shared.infrastructure.http.authentication import API_KEY_ACCESS
from features.verification.infrastructure.api.schemas import (
    CancellationResponse,
    VerificationLaunchedResponse,
)

router = APIRouter(tags=["Releases"])


@router.post("/api/v1/releases/{id}/verify", status_code=status.HTTP_202_ACCEPTED, openapi_extra=API_KEY_ACCESS, response_model=VerificationLaunchedResponse)
@rate_limit_api_key()
async def verify_release(
    request: Request,
    id: UUID,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.EXECUTE_VERIFICATION))],
    _: Annotated[None, Depends(require_release_access())],
    launch_verification: Annotated[LaunchVerification, Depends(provide_launch_verification)],
):
    """ Lanza la verificación asíncrona.

    Atributos:
        - id: ID de la release a verificar.
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - 202 Accepted con el ID de la tarea de verificación y el nuevo estado de
            la release si se lanza exitosamente
        - 403 Forbidden si el usuario no tiene permiso para verificar
        - 404 Not Found si la release no se encuentra
        - 409 Conflict si la release no se encuentra en un estado válido para iniciar la verificación
        - 500 Internal Server Error para cualquier otro error inesperado
    """
    try:
        task_id = await launch_verification.execute(
            release_id=id,
            requested_by=current_user.user_id,
        )
        return {
            "task_id": task_id,
            "status": ReleaseStatus.EN_VERIFICACION
        }
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))


@router.post("/api/v1/releases/{id}/cancel", status_code=status.HTTP_200_OK, openapi_extra=API_KEY_ACCESS, response_model=CancellationResponse)
@rate_limit_api_key()
@handle_internal_errors
async def cancel_verification(
    request: Request,
    id: UUID,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.EXECUTE_VERIFICATION))],
    _: Annotated[None, Depends(require_release_access())],
    use_case: Annotated[CancelVerification, Depends(provide_cancel_verification)],
):
    """ Cancela una verificación en curso y revierte la release a su estado anterior.

    Atributos:
        - id: ID de la release cuya verificación se quiere cancelar.
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - 200 OK si la verificación se cancela exitosamente
        - 403 Forbidden si el usuario no tiene permiso
        - 404 Not Found si la release no se encuentra
        - 409 Conflict si la release no está en verificación
    """
    try:
        cancelled = await use_case.execute(release_id=id)
        return {"cancelled": cancelled}
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
