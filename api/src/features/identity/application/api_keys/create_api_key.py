import logging
from typing import Optional
from uuid import UUID
import secrets
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from features.identity.domain.api_key import APIKey
from shared.domain.exceptions import ValidationError
from features.identity.application.ports.i_api_key_repository import IAPIKeyRepository
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent
from features.identity.application.api_keys.key_hash import hash_api_key


_log = logging.getLogger(__name__)


class CreateApiKey:
    """Emite una clave API; solo se muestra una vez."""

    def __init__(
        self,
        api_key_repository: IAPIKeyRepository,
        *,
        audit_logger: IAuditLogger,
        api_key_pepper: str,
    ) -> None:
        self._repo = api_key_repository
        self._audit_logger = audit_logger
        self._api_key_pepper = api_key_pepper

    async def execute(
        self, user_id: UUID, organization_id: UUID, name: str, expires_in_days: Optional[int] = None
    ) -> dict:
        if not name:
            raise ValidationError("El nombre del API key es requerido")

        existing_keys = await self._repo.list_by_user(user_id)
        active_keys = [k for k in existing_keys if k.is_active]
        if len(active_keys) >= 5:
            raise ValidationError("Se ha alcanzado el límite máximo de 5 claves API activas por usuario")

        raw_key = f"svk_{secrets.token_urlsafe(32)}"
        key_hash = hash_api_key(raw_key, self._api_key_pepper)
        prefix = raw_key[:12]
        expires_at = None
        if expires_in_days:
            expires_at = datetime.now(timezone.utc) + timedelta(days=expires_in_days)

        api_key = APIKey(
            id=uuid4(),
            user_id=user_id,
            organization_id=organization_id,
            name=name,
            key_hash=key_hash,
            prefix=prefix,
            is_active=True,
            created_at=datetime.now(timezone.utc),
            expires_at=expires_at,
        )
        saved = await self._repo.save(api_key)

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.API_KEY_CREATED,
            user_id=user_id,
            organization_id=organization_id,
            resource_type="api_key",
            resource_id=saved.id,
            details={"name": name, "expires_in_days": expires_in_days},
        ))
        _log.info("API key created: user=%s org=%s id=%s", user_id, organization_id, saved.id)

        return {
            "id": str(saved.id),
            "user_id": str(saved.user_id),
            "organization_id": str(saved.organization_id),
            "name": saved.name,
            "key": raw_key,
            "prefix": saved.prefix,
            "expires_at": saved.expires_at.isoformat() if saved.expires_at else None,
            "is_active": saved.is_active,
            "created_at": saved.created_at.isoformat(),
        }
