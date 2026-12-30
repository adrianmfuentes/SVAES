from features.identity.application.authentication.results import AuthTokens, LoginResult
from features.identity.application.ports.i_token_issuer import ITokenIssuer
from features.identity.domain.user import User
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent


def issue_tokens(user: User, token_service: ITokenIssuer, audit_logger: IAuditLogger) -> LoginResult:
    """Emite el par de tokens de una sesión y lo audita."""
    access_token = token_service.create_access_token(
        user_id=user.id,
        role=user.role.value,
        email=user.email,
        organization_id=user.organization_id,
        expires_in=3600,
        token_version=user.token_version,
    )
    refresh_token = token_service.create_refresh_token(
        user_id=user.id,
        role=user.role.value,
        email=user.email,
        organization_id=user.organization_id,
        token_version=user.token_version,
    )
    tokens = AuthTokens(access_token=access_token, refresh_token=refresh_token)
    audit_logger.log(AuditEntry(
        event=AuditEvent.LOGIN_SUCCESS,
        user_id=user.id,
        organization_id=user.organization_id,
        resource_type="user",
        resource_id=user.id,
    ))
    return LoginResult(tokens=tokens, user_id=user.id, role=user.role.value)
