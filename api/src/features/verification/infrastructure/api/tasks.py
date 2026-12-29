from typing import Annotated, Optional
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict
from shared.infrastructure.rate_limit import rate_limit_api_key
from shared.infrastructure.http.authentication import get_current_user, CurrentUser
from shared.infrastructure.http.authorization import require_task_access
from shared.infrastructure.queue.celery_app import celery_app
from shared.infrastructure.api_errors import handle_internal_errors
from features.verification.application.execution.get_task_status import GetTaskStatus
from features.verification.infrastructure.api.providers import (
    provide_get_task_status,
)
from shared.infrastructure.http.authentication import API_KEY_ACCESS

router = APIRouter(tags=["Tasks"])


class TaskProgressInfo(BaseModel):
    model_config = ConfigDict(extra='forbid')
    current: int
    total: int
    stage: str
    pct: int


class TaskStatusResponse(BaseModel):
    model_config = ConfigDict(extra='forbid')
    task_id: str
    status: str
    result: Optional[str] = None
    progress: Optional[TaskProgressInfo] = None


@router.get("/api/v1/tasks/{task_id}", response_model=TaskStatusResponse, openapi_extra=API_KEY_ACCESS)
@rate_limit_api_key()
@handle_internal_errors
async def get_task_status(
    request: Request,
    task_id: str,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    use_case: Annotated[GetTaskStatus, Depends(provide_get_task_status)],
    owns_task: Annotated[bool, Depends(require_task_access())],
):
    task_status = await use_case.execute(task_id)
    celery_result = celery_app.AsyncResult(task_id)
    result_value = celery_result.result if owns_task and celery_result.ready() else None

    progress: Optional[TaskProgressInfo] = None
    if celery_result.state == 'PROGRESS' and isinstance(celery_result.info, dict):
        info = celery_result.info
        try:
            progress = TaskProgressInfo(
                current=int(info.get('current', 0)),
                total=int(info.get('total', 1)),
                stage=str(info.get('stage', 'loading')),
                pct=int(info.get('pct', 0)),
            )
        except Exception:
            pass
    elif celery_result.state == 'SUCCESS':
        progress = TaskProgressInfo(current=1, total=1, stage='complete', pct=100)
    elif celery_result.state in ('FAILURE', 'REVOKED'):
        progress = TaskProgressInfo(current=0, total=1, stage='failed', pct=0)

    return TaskStatusResponse(
        task_id=task_id,
        status=task_status.value,
        result=str(result_value) if result_value is not None else None,
        progress=progress,
    )
