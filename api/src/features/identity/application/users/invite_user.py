import logging
import asyncio
from datetime import datetime, timezone, timedelta
from typing import Optional
from uuid import UUID, uuid4

from features.identity.application.ports.i_user_repository import IUserRepository
from features.identity.application.ports.i_organization_directory import IOrganizationDirectory
from features.identity.application.ports.i_user_membership_repository import IUserMembershipRepository
from features.identity.application.ports.i_password_hasher import IPasswordHasher
from features.identity.domain.user import User, UserMembership
from shared.domain.enums import UserRole
from shared.domain.exceptions import EntityNotFoundError, DuplicateEntityError
from shared.application.i_audit_logger import IAuditLogger
from shared.domain.audit import AuditEntry, AuditEvent
from features.identity.application.users.organization_role import ensure_organization_role


_log = logging.getLogger(__name__)


class InviteUser:
    """Invita a una persona a una organización."""

    def __init__(
        self,
        user_repository: IUserRepository,
        organization_repository: IOrganizationDirectory,
        password_hasher: IPasswordHasher,
        user_membership_repository: Optional[IUserMembershipRepository] = None,
        *,
        audit_logger: IAuditLogger,
    ) -> None:
        self._user_repo = user_repository
        self._org_repo = organization_repository
        self._password_hasher = password_hasher
        self._membership_repo = user_membership_repository
        self._audit_logger = audit_logger

    async def execute(self, organization_id: UUID, email: str, role: UserRole, requested_by: UUID) -> User:
        ensure_organization_role(role)
        org = await self._org_repo.get_by_id(organization_id)
        if not org:
            raise EntityNotFoundError(f"Organización no encontrada: {organization_id}")

        now = datetime.now(timezone.utc)
        activation_token = str(uuid4())
        activation_token_expiry = now + timedelta(hours=24)

        existing = await self._user_repo.get_by_email(email)
        if existing:
            created = await self._invite_existing_user(
                existing, organization_id, role, activation_token, activation_token_expiry
            )
        else:
            created = await self._invite_new_user(
                email, organization_id, role, activation_token, activation_token_expiry
            )

        self._audit_logger.log(AuditEntry(
            event=AuditEvent.USER_INVITED,
            user_id=requested_by,
            organization_id=organization_id,
            resource_type="user",
            resource_id=created.id,
            details={"email": email, "role": role.value},
        ))
        _log.info("User invited: by=%s org=%s role=%s", requested_by, organization_id, role.value)

        return created

    async def _invite_existing_user(
        self,
        existing: User,
        organization_id: UUID,
        role: UserRole,
        activation_token: str,
        activation_token_expiry: datetime,
    ) -> User:
        if not self._membership_repo:
            if existing.organization_id is not None:
                raise DuplicateEntityError(f"El usuario {existing.email} ya pertenece a una organización")
            existing.organization_id = organization_id
            existing.role = role
            existing.activation_token = activation_token
            existing.activation_token_expiry = activation_token_expiry
            existing.is_active = False
            return await self._user_repo.update(existing)

        already_member = await self._membership_repo.get(existing.id, organization_id)
        if already_member:
            raise DuplicateEntityError(f"El usuario {existing.email} ya pertenece a esta organización")
        await self._membership_repo.create(UserMembership(
            id=uuid4(), user_id=existing.id, organization_id=organization_id, role=role,
        ))
        if existing.organization_id is not None:
            existing.role = role
            return existing

        existing.organization_id = organization_id
        existing.role = role
        existing.activation_token = activation_token
        existing.activation_token_expiry = activation_token_expiry
        existing.is_active = False
        return await self._user_repo.update(existing)

    async def _invite_new_user(
        self,
        email: str,
        organization_id: UUID,
        role: UserRole,
        activation_token: str,
        activation_token_expiry: datetime,
    ) -> User:
        temp_password = await asyncio.to_thread(self._password_hasher.hash_password, str(uuid4())[:8])
        user = User(
            id=uuid4(),
            email=email,
            hashed_password=temp_password,
            display_name=email.split("@")[0],
            role=role,
            organization_ids=[organization_id],
            is_active=False,
            activation_token=activation_token,
            activation_token_expiry=activation_token_expiry,
        )
        created = await self._user_repo.create(user)
        if self._membership_repo:
            await self._membership_repo.create(UserMembership(
                id=uuid4(), user_id=created.id, organization_id=organization_id, role=role,
            ))
        return created
