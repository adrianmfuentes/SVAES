from fastapi import APIRouter

from .release_crud import router as release_crud_router
from .release_artifacts import router as release_artifacts_router
from .artifact_import import router as artifact_import_router


router = APIRouter()
router.include_router(release_crud_router)
router.include_router(release_artifacts_router)
router.include_router(artifact_import_router)
