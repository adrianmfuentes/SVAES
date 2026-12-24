"""Casos de uso y puertos que consumen los routers de `reporting`; `bootstrap` rellena `app.state`."""
from fastapi import Request


def get_release_repository(request: Request):
    return request.app.state.release_repository()


def get_verification_result_repository(request: Request):
    return request.app.state.verification_result_repository()
