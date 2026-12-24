"""Casos de uso que consumen los routers de `audit`; `bootstrap` rellena `app.state`."""
from shared.infrastructure.http.providers import use_case


provide_list_audit_logs = use_case("list_audit_logs")
