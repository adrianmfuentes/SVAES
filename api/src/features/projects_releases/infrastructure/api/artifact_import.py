from typing import Annotated, List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict

from features.projects_releases.application.ports.i_artifact_service import IArtifactService
from features.projects_releases.application.ports.i_connector_gateway import IArtifactRefVerifier
from features.projects_releases.application.ports.i_release_service import IReleaseService
from features.projects_releases.infrastructure.api.providers import (
    get_artifact_ref_verifier,
    get_artifact_service,
    get_release_service,
)
from shared.domain.enums import Permission
from shared.domain.exceptions import ValidationError
from shared.infrastructure.api_errors import ERROR_INTERNO
from shared.infrastructure.http.authentication import CurrentUser
from shared.infrastructure.http.authorization import require_permission, require_release_access
from .releases_schemas import ArtifactCreateRequest, RELEASE_NOT_FOUND

router = APIRouter(tags=["Releases"])




class ImportArtifactsRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    artifacts: List[ArtifactCreateRequest]


@router.post("/api/v1/releases/{id}/artifacts/import", status_code=status.HTTP_202_ACCEPTED)
async def import_artifacts(
    id: UUID,
    payload: ImportArtifactsRequest,
    current_user: Annotated[CurrentUser, Depends(require_permission(Permission.UPDATE_OWN_RELEASES))],
    _: Annotated[None, Depends(require_release_access())],
    service: Annotated[IArtifactService, Depends(get_artifact_service)],
    connector_service: Annotated[IArtifactRefVerifier, Depends(get_artifact_ref_verifier)],
    release_service: Annotated[IReleaseService, Depends(get_release_service)],
):
    """Importa múltiples artefactos a una release desde un fichero CSV.

    Permite la importación masiva de artefactos a partir de un archivo CSV
    proporcionado en la solicitud. La operación se ejecuta de forma asíncrona.

    Atributos:
        - id: ID de la release a la que se importarán los artefactos.
        - current_user: Usuario autenticado con permisos del token JWT.
        - service: Instancia del servicio de artefactos (inyección de dependencias).

    Retorna:
        - 202 Accepted si la importación se inicia exitosamente.
        - 403 Forbidden si el usuario no tiene acceso a la release.
        - 404 Not Found si la release no se encuentra.
        - 422 Unprocessable Entity si el fichero CSV no es válido.
        - 500 Internal Server Error para cualquier otro error inesperado.
    """
    try:
        release = await release_service.get_release(id)
        if not release:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=RELEASE_NOT_FOUND)
        imported = []
        for artifact_data in payload.artifacts:
            await connector_service.verify_artifact_ref(
                connector_id=artifact_data.connector_instance_id,
                external_ref=artifact_data.external_ref,
                organization_id=release.organization_id,
            )
            artifact = await service.add_artifact(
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
