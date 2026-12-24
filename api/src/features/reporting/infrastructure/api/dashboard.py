from typing import Annotated, Any, List
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel
from features.verification.application.ports.i_verification_result_repository import IVerificationResultRepository
from features.projects_releases.application.ports.i_release_repository import IReleaseRepository
from features.reporting.application.use_cases.get_dashboard_metrics import GetDashboardMetricsUseCase
from features.reporting.infrastructure.api.providers import (
    get_release_repository,
    get_verification_result_repository,
)
from shared.infrastructure.http.authentication import get_current_user, CurrentUser
from shared.domain.enums import UserRole
from shared.infrastructure.api_errors import ERROR_INTERNO

router = APIRouter(tags=["Dashboard"])

class DashboardMetricsResponse(BaseModel):
    total_releases: int
    valid_releases: int
    invalid_releases: int
    pending_releases: int
    total_verifications: int
    pass_rate: float
    temporal_data: List[Any] = []
    top_failed_rules: List[Any] = []


@router.get("/api/v1/dashboard/metrics")
async def get_dashboard_metrics(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    release_repo: Annotated[IReleaseRepository, Depends(get_release_repository)],
    verification_repo: Annotated[IVerificationResultRepository, Depends(get_verification_result_repository)],
    org_id: Annotated[UUID | None, Query(description="Filter by organization ID")] = None,
):
    """Endpoint para obtener métricas del dashboard.

    Si se proporciona org_id, retorna métricas de esa organización (requiere acceso).
    Si no se proporciona org_id, retorna métricas basadas en las organizaciones
    a las que el usuario tiene acceso.

    Atributos:
        - org_id: UUID opcional - Filtrar por ID de organización.
        - current_user: Usuario autenticado con permisos del token JWT.
        - release_repo: Repositorio de releases inyectado.
        - verification_repo: Repositorio de resultados de verificación inyectado.

    Retorna:
        - Métricas agregadas del dashboard incluyendo totales de releases,
          verificaciones y tasa de aprobación.
    """
    try:
        if org_id:
            if current_user.organization_id != org_id and current_user.role != UserRole.U3:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="No tienes acceso a esta organización",
                )
            target_org_id = org_id
        else:
            target_org_id = current_user.organization_id if current_user.organization_id else None
            if not target_org_id:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="org_id es requerido")

        use_case = GetDashboardMetricsUseCase(
            release_repository=release_repo,
            verification_repository=verification_repo,
        )
        metrics = await use_case.execute(target_org_id)
        return DashboardMetricsResponse(
            total_releases=metrics.total_releases,
            valid_releases=metrics.valid_releases,
            invalid_releases=metrics.invalid_releases,
            pending_releases=metrics.pending_releases,
            total_verifications=metrics.total_verifications,
            pass_rate=metrics.pass_rate,
            temporal_data=metrics.temporal_data,
            top_failed_rules=metrics.top_failed_rules,
        )
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=ERROR_INTERNO)