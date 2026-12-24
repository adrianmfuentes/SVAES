from features.audit.application.logs.list_audit_logs import ListAuditLogs
from features.audit.infrastructure.audit_log_repository import SqlAuditLogRepository


def build_list_audit_logs() -> ListAuditLogs:
    return ListAuditLogs(SqlAuditLogRepository())
