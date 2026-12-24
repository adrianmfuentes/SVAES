import logging
from uuid import UUID

from features.identity.application.ports.i_user_repository import IUserRepository
from features.identity.application.ports.i_token_issuer import ITokenIssuer
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent


_log = logging.getLogger(__name__)


class LogoutUser:
    """Cierra la sesión e invalida los tokens emitidos."""

    def __init__(
        self,
        user_repository: IUserRepository,
        token_service: ITokenIssuer,
        *,
        audit_logger: IAuditLogger,
    ) -> None:
        self._user_repo = user_repository
        self._token_service = token_service
        self._audit_logger = audit_logger

    async def execute(self, user_id: UUID, token: str) -> None:
        self._token_service.blacklist_token(token, 0)
        user = await self._user_repo.get_by_id(user_id)
        if user:
            user.token_version += 1
            await self._user_repo.update(user)
        self._audit_logger.log(AuditEntry(
            event=AuditEvent.USER_LOGGED_OUT,
            user_id=user_id,
            organization_id=None,
            resource_type="user",
            resource_id=user_id,
        ))
        _log.info("User logged out: user=%s", user_id)
