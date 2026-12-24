"""Casos de uso y puertos que consumen los routers de `audit`; `bootstrap` rellena `app.state`."""
from fastapi import Request

from features.audit.application.list_audit_logs import ListAuditLogs


def get_list_audit_logs(request: Request) -> ListAuditLogs:
    return request.app.state.list_audit_logs()
