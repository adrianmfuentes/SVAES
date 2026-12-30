"""Respuestas HTTP de identidad."""
from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from shared.infrastructure.http.schemas import ResponseModel


class AccessRequestCreatedResponse(ResponseModel):
    id: str
    status: str


class AccessRequestResponse(ResponseModel):
    id: str
    requester_name: str
    requester_email: str
    organization_name: str
    organization_description: Optional[str]
    slug_preview: Optional[str]
    status: str
    rejection_reason: Optional[str]
    created_at: Optional[str]


class AccountResponse(ResponseModel):
    id: str
    email: str
    display_name: Optional[str]
    role: str


class ProfileResponse(AccountResponse):
    organization_id: Optional[str]
    totp_enabled: bool


class ExportedUser(AccountResponse):
    is_active: bool
    created_at: Optional[str]
    updated_at: Optional[str]
    terms_accepted_at: Optional[str]
    privacy_accepted_at: Optional[str]
    organization_ids: list[str]


class UserDataExport(ResponseModel):
    schema_version: str
    export_format: str
    user: ExportedUser


class MyOrganization(ResponseModel):
    organization_id: str
    name: str
    slug: str
    role: str
    is_active: bool


class TokenResponse(ResponseModel):
    access_token: str
    refresh_token: str
    token_type: str


class LoginResponse(TokenResponse):
    user_id: str
    role: str


class TwoFactorChallengeResponse(ResponseModel):
    requires_2fa: bool
    totp_token: str


class SwitchOrganizationResponse(TokenResponse):
    organization_id: str
    role: str


class ApiKeySummary(ResponseModel):
    id: str
    name: str
    prefix: str
    is_active: bool
    expires_at: Optional[str]
    created_at: str
    last_used_at: Optional[str]


class TotpSetupResponse(ResponseModel):
    totp_uri: str
    secret: str
    qr_data_url: str


class RegisteredResponse(ResponseModel):
    user_id: str
    links: dict[str, str]


class RoleResponse(ResponseModel):
    id: str
    name: str
    permissions: list[str]


class RoleStateResponse(RoleResponse):
    is_active: bool


class UserSummary(AccountResponse):
    is_active: bool


class InvitedUserResponse(ResponseModel):
    id: str
    email: str
    role: str
    message: str


class UserRoleResponse(ResponseModel):
    id: str
    email: str
    role: str


class UserActivationResponse(ResponseModel):
    id: str
    email: str
    is_active: bool
