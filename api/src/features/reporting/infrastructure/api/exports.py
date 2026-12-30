import os
import tempfile
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status, Request
from fastapi.responses import FileResponse

from features.reporting.application.ports.i_report_sources import IVerificationResultLookup
from shared.infrastructure.rate_limit import rate_limit_api_key
from shared.domain.enums import Permission
from shared.infrastructure.api_errors import ERROR_INTERNO
from shared.infrastructure.http.authentication import CurrentUser
from shared.infrastructure.http.authorization import (
    require_permission,
    require_project_access,
    require_release_access,
)
from features.reporting.application.exports.export_project_results_to_csv import ExportProjectResultsToCsv
from features.reporting.application.exports.export_verification_to_pdf import ExportVerificationToPdf
from features.reporting.infrastructure.api.providers import (
    get_verification_result_lookup,
    provide_export_project_results_to_csv,
    provide_export_verification_to_pdf,
)
from shared.infrastructure.http.authentication import API_KEY_ACCESS

router = APIRouter(tags=["Releases"])


@router.get("/api/v1/releases/{id}/results/{rid}/export", status_code=status.HTTP_200_OK, openapi_extra=API_KEY_ACCESS, response_class=FileResponse, responses={200: {"content": {"application/pdf": {}}}})
@rate_limit_api_key()
async def export_verification_result_pdf(
    request: Request,
    id: UUID,
    rid: UUID,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.VIEW_OWN_HISTORY))],
    _: Annotated[None, Depends(require_release_access())],
    verifications: Annotated[IVerificationResultLookup, Depends(get_verification_result_lookup)],
    export_verification_to_pdf: Annotated[ExportVerificationToPdf, Depends(provide_export_verification_to_pdf)],
    format: Annotated[Literal["pdf"], Query(description="Formato de exportación")] = "pdf",
    lang: Annotated[str, Query(description="Idioma del informe (es/en)")] = "es",
):
    """Exporta el resultado de una verificación a formato PDF.

    Atributos:
        - id: ID de la release a la que pertenece la verificación.
        - rid: ID de la verificación individual a exportar.
        - format: Formato de exportación (solo PDF soportado actualmente).
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - 200 OK con el archivo PDF si se exporta exitosamente
        - 400 Bad Request si el formato no es soportado
        - 403 Forbidden si el usuario no tiene acceso
        - 404 Not Found si la release o la verificación no se encuentran
        - 500 Internal Server Error para cualquier otro error inesperado
    """
    try:
        if format != "pdf":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Formato no soportado. Use format=pdf")
        result = await verifications.get_verification_result(release_id=id, result_id=rid)
        if not result:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Verificación no encontrada")
        safe_lang = lang if lang in ("es", "en") else "es"
        pdf_path = await export_verification_to_pdf.execute(release_id=id, result_id=rid, lang=safe_lang)
        if not os.path.realpath(pdf_path).startswith(tempfile.gettempdir()):
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=ERROR_INTERNO)
        safe_filename = f"verification_{rid}.pdf".replace("\\", "_").replace("/", "_")
        return FileResponse(pdf_path, media_type="application/pdf", filename=safe_filename)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=ERROR_INTERNO)


@router.get("/api/v1/projects/{project_id}/results/export", status_code=status.HTTP_200_OK, openapi_extra=API_KEY_ACCESS, response_class=FileResponse, responses={200: {"content": {"text/csv": {}}}})
@rate_limit_api_key()
async def export_project_results_csv(
    request: Request,
    project_id: UUID,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.VIEW_ORG_PROJECTS))],
    _: Annotated[None, Depends(require_project_access())],
    export_project_results_to_csv: Annotated[ExportProjectResultsToCsv, Depends(provide_export_project_results_to_csv)],
    format: Annotated[Literal["csv"], Query(description="Formato de exportación")] = "csv",
):
    """Exporta el historial de verificaciones de un proyecto a formato CSV.

    Atributos:
        - project_id: ID del proyecto cuyas verificaciones se exportarán.
        - format: Formato de exportación (solo CSV soportado actualmente).
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - 200 OK con el archivo CSV si se exporta exitosamente
        - 400 Bad Request si el formato no es soportado
        - 403 Forbidden si el usuario no tiene acceso al proyecto
        - 500 Internal Server Error para cualquier otro error inesperado
    """
    try:
        if format != "csv":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Formato no soportado. Use format=csv")
        csv_path = await export_project_results_to_csv.execute(project_id=project_id)
        if not os.path.realpath(csv_path).startswith(tempfile.gettempdir()):
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=ERROR_INTERNO)
        safe_filename = f"project_{project_id}_results.csv".replace("\\", "_").replace("/", "_")
        return FileResponse(csv_path, media_type="text/csv", filename=safe_filename)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=ERROR_INTERNO)
