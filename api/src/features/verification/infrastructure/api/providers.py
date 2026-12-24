"""Casos de uso y puertos que consumen los routers de `verification`; `bootstrap` rellena `app.state`."""
from fastapi import Request

from features.verification.application.ports.i_rules_service import IRulesService
from features.verification.application.ports.i_verification_service import IVerificationService
from features.verification.application.ports.i_profile_service import IProfileService
from features.verification.application.ports.i_task_service import ITaskService
from features.verification.application.ports.i_template_service import ITemplateService


def get_profile_service(request: Request) -> IProfileService:
    return request.app.state.profile_service()


def get_task_service(request: Request) -> ITaskService:
    return request.app.state.task_service()


def get_template_service(request: Request) -> ITemplateService:
    return request.app.state.template_service()


def get_verification_service(request: Request) -> IVerificationService:
    return request.app.state.verification_service()


def get_rules_service(request: Request) -> IRulesService:
    return request.app.state.rules_service()
