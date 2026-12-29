from typing import Annotated, List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Request
from pydantic import BaseModel, ConfigDict

from features.projects_releases.application.ports.i_connector_gateway import IArtifactRefVerifier
from shared.infrastructure.rate_limit import rate_limit_api_key
from shared.domain.enums import Permission
from shared.domain.exceptions import ValidationError
from shared.infrastructure.api_errors import ERROR_INTERNO
from shared.infrastructure.http.authentication import CurrentUser
from shared.infrastructure.http.authorization import require_permission, require_release_access
from .releases_schemas import ArtifactCreateRequest, RELEASE_NOT_FOUND
from features.projects_releases.application.artifacts.add_artifact import AddArtifact
from features.projects_releases.application.releases.get_release import GetRelease
from features.projects_releases.infrastructure.api.providers import (
    get_artifact_ref_verifier,
    provide_add_artifact,
    provide_get_release,
)
from shared.infrastructure.http.authentication import API_KEY_ACCESS
from features.projects_releases.infrastructure.api.schemas import (
    ArtifactImportResponse,
)

router = APIRouter(tags=["Releases"])




class ImportArtifactsRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    artifacts: List[ArtifactCreateRequest]


@router.post("/api/v1/releases/{id}/artifacts/import", status_code=status.HTTP_202_ACCEPTED, openapi_extra=API_KEY_ACCESS, response_model=ArtifactImportResponse)
@rate_limit_api_key()
async def import_artifacts(
    request: Request,
    id: UUID,
    payload: ImportArtifactsRequest,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.UPDATE_OWN_RELEASES))],
    _: Annotated[None, Depends(require_release_access())],
    add_artifact: Annotated[AddArtifact, Depends(provide_add_artifact)],
    connector_service: Annotated[IArtifactRefVerifier, Depends(get_artifact_ref_verifier)],
    get_release: Annotated[GetRelease, Depends(provide_get_release)],
):
    """Importa múltiples artefactos a una release desde un fichero CSV.

    Permite la importación masiva de artefactos a partir de un archivo CSV
    proporcionado en la solicitud. La operación se ejecuta de forma asíncrona.

    Atributos:
        - id: ID de la release a la que se importarán los artefactos.
        - current_user: Usuario autenticado con permisos del token JWT.

    Retorna:
        - 202 Accepted si la importación se inicia exitosamente.
        - 403 Forbidden si el usuario no tiene acceso a la release.
        - 404 Not Found si la release no se encuentra.
        - 422 Unprocessable Entity si el fichero CSV no es válido.
        - 500 Internal Server Error para cualquier otro error inesperado.
    """
    try:
        release = await get_release.execute(id)
        if not release:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=RELEASE_NOT_FOUND)
        imported = []
        for artifact_data in payload.artifacts:
            await connector_service.verify_artifact_ref(
                connector_id=artifact_data.connector_instance_id,
                external_ref=artifact_data.external_ref,
                organization_id=release.organization_id,
            )
            artifact = await add_artifact.execute(
                release_id=id,
                connector_instance_id=artifact_data.connector_instance_id,
                connector_implementation=artifact_data.connector_implementation,
                artifact_type=artifact_data.artifact_type,
                external_ref=artifact_data.external_ref,
                description=artifact_data.description,
                metadata=artifact_data.metadata,
            )
            imported.append({"id": str(artifact.id), "external_ref": artifact.external_ref})
        return {"imported": imported, "count": len(imported)}
    except HTTPException:
        raise
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e))
    except Exception:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=ERROR_INTERNO)
