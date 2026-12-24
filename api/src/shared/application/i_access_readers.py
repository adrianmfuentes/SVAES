"""Puertos de solo lectura que necesitan los guards de autenticación y autorización.

Son estructurales (`Protocol`): los repositorios de cada feature los cumplen sin
que `shared` tenga que conocerlos. `bootstrap` decide la implementación.
"""
from typing import Any, Protocol
from uuid import UUID


class ITokenDecoder(Protocol):
    def decode_token(self, token: str) -> Any:
        """Claims del token; `ValueError` si no es válido."""


class IApiKeyValidator(Protocol):
    async def validate_api_key(self, raw_key: str) -> Any:
        """API key vigente (`user_id`, `organization_id`) o None."""


class IUserReader(Protocol):
    async def get_by_id(self, user_id: UUID) -> Any: ...


class IOrganizationReader(Protocol):
    async def get_by_id(self, organization_id: UUID) -> Any: ...


class IMembershipReader(Protocol):
    async def get(self, user_id: UUID, organization_id: UUID) -> Any: ...


class IProjectReader(Protocol):
    async def get_by_id(self, project_id: UUID) -> Any: ...


class IReleaseReader(Protocol):
    async def get_by_id(self, release_id: UUID) -> Any: ...

    async def get_id_by_pending_task(self, task_id: str) -> UUID | None: ...


class IConnectorReader(Protocol):
    async def get_by_id(self, connector_id: UUID) -> Any: ...


class IProfileReader(Protocol):
    async def get_by_id(self, profile_id: UUID) -> Any: ...


class IRuleReader(Protocol):
    async def get_by_id(self, rule_id: UUID) -> Any: ...


class ICustomRoleReader(Protocol):
    async def get_by_id(self, role_id: UUID) -> Any: ...


class IApiKeyReader(Protocol):
    async def get_by_id(self, key_id: UUID) -> Any: ...


class INotificationChannelReader(Protocol):
    async def get_channel_by_id(self, channel_id: UUID) -> Any: ...
