"""Casos de uso y puertos que consumen los routers de `admin`; `bootstrap` rellena `app.state`."""
from fastapi import Request

from features.admin.application.ports.i_rules_service import IRulesService


def get_rules_service(request: Request) -> IRulesService:
    return request.app.state.rules_service()
