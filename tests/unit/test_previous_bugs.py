"""Regresiones: API key de otra organización y 4xx convertidos en 500."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from features.verification.infrastructure.api.templates import list_templates
from shared.domain.enums import UserRole
from shared.infrastructure.http.authentication import CurrentUser, _validate_api_key


def _validate(*, owner=False, membership_role=None):
    user_id, key_org = uuid4(), uuid4()
    user = SimpleNamespace(
        is_active=True, role=UserRole.U4, organization_id=uuid4(), email="a@b.c"
    )
    org = SimpleNamespace(owner_id=user_id if owner else uuid4())
    membership = SimpleNamespace(role=membership_role) if membership_role else None
    return _validate_api_key(
        "svk_x",
        AsyncMock(validate_api_key=AsyncMock(
            return_value=SimpleNamespace(user_id=user_id, organization_id=key_org)
        )),
        AsyncMock(get_by_id=AsyncMock(return_value=user)),
        AsyncMock(get_by_id=AsyncMock(return_value=org)),
        AsyncMock(get=AsyncMock(return_value=membership)),
    )


async def test_key_of_other_org_uses_membership_role():
    current = await _validate(membership_role=UserRole.U2)
    assert current.role == UserRole.U2


async def test_key_of_other_owned_org_is_admin():
    current = await _validate(owner=True)
    assert current.role == UserRole.U4


async def test_key_of_foreign_org_is_rejected():
    assert await _validate() is None


async def test_list_templates_without_org_is_400():
    user = CurrentUser(user_id=uuid4(), role=UserRole.U2, email="a@b.c")
    with pytest.raises(HTTPException) as error:
        await list_templates(user, AsyncMock(), MagicMock())
    assert error.value.status_code == 400
