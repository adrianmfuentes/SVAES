"""Resultados de los casos de uso de autenticación."""
from dataclasses import dataclass
from typing import Optional
from uuid import UUID


@dataclass
class AuthTokens:
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


@dataclass
class LoginResult:
    requires_2fa: bool = False
    totp_token: Optional[str] = None
    tokens: Optional[AuthTokens] = None
    user_id: Optional[UUID] = None
    role: Optional[str] = None
