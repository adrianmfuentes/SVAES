from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from features.audit.infrastructure.api.providers import provide_list_audit_logs
from shared.infrastructure.http.authentication import CurrentUser
from shared.infrastructure.http.authorization import require_role
from shared.domain.enums import UserRole
from features.audit.application.logs.list_audit_logs import ListAuditLogs
from shared.infrastructure.http.pagination import Pagination

router = APIRouter(tags=["Audit"])


class AuditLogEntry(BaseModel):
    id: str
    timestamp: str
    action: str
    category: str
    actor_id: str
    actor_role: str
    target_type: Optional[str] = None
    target_id: Optional[str] = None
    result: str
    ip_address: Optional[str] = None


class AuditLogsResponse(BaseModel):
    total: int
    logs: List[AuditLogEntry]


@router.get("/api/v1/audit/logs", response_model=AuditLogsResponse)
async def get_audit_logs(
    current_user: Annotated[CurrentUser, Depends(require_role(UserRole.U3))],
    use_case: Annotated[ListAuditLogs, Depends(provide_list_audit_logs)],
    page: Annotated[Pagination, Depends()],
    category: Annotated[Optional[str], Query(description="Filtrar por categoría: auth, admin, release, connector, config")] = None,
    result: Annotated[Optional[str], Query(description="Filtrar por resultado: success, failure")] = None,
):
    data = await use_case.execute(category, result, page.fetch, page.skip)
    data["logs"] = page.window(data["logs"])
    return data
