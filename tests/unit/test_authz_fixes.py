"""Aislamiento entre organizaciones, rol por organización, registro y rate limit."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from shared.infrastructure.http.authentication import CurrentUser
from shared.infrastructure.http.authorization import (
    require_connector_access,
    require_permission,
    require_profile_access,
    require_project_access,
    require_rule_access,
)
from shared.domain.enums import Permission, UserRole
from shared.infrastructure.rate_limit import client_ip


def _user(role=UserRole.U4, org=None):
    return CurrentUser(user_id=uuid4(), role=role, email="a@b.com", organization_id=org or uuid4())


def _repo(value):
    repo = MagicMock()
    repo.get_by_id = AsyncMock(return_value=value)
    repo.get = AsyncMock(return_value=value)
    return repo


def _request(**path_params):
    return SimpleNamespace(path_params={k: str(v) for k, v in path_params.items()})


async def _check(permission, user, org_id, membership, owner_id=None):
    dependency = require_permission(permission)
    return await dependency(
        _request(org_id=org_id), user, _repo(SimpleNamespace(owner_id=owner_id or uuid4())), _repo(membership)
    )


async def test_manager_elsewhere_is_operator_in_other_org():
    with pytest.raises(HTTPException) as err:
        await _check(Permission.MANAGE_CONNECTORS, _user(), uuid4(), SimpleNamespace(role=UserRole.U2))
    assert err.value.status_code == 403


async def test_operator_elsewhere_is_manager_where_membership_says():
    result = await _check(
        Permission.MANAGE_CONNECTORS, _user(UserRole.U2), uuid4(), SimpleNamespace(role=UserRole.U4)
    )
    assert result.role == UserRole.U4


async def test_non_member_cannot_read_other_org_projects():
    with pytest.raises(HTTPException) as err:
        await _check(Permission.VIEW_ORG_PROJECTS, _user(), uuid4(), None)
    assert err.value.status_code == 403


async def test_owner_is_manager_in_owned_org():
    user = _user(UserRole.U2)
    result = await _check(Permission.MANAGE_CONNECTORS, user, uuid4(), None, owner_id=user.user_id)
    assert result.role == UserRole.U4


async def test_project_of_another_org_rejected_under_org_route():
    user = _user()
    project = SimpleNamespace(organization_id=user.organization_id)
    with pytest.raises(HTTPException):
        await require_project_access()(uuid4(), user, _repo(project), _repo(None), org_id=uuid4())


async def test_connector_of_another_org_rejected_under_org_route():
    user = _user()
    connector = SimpleNamespace(organization_id=user.organization_id)
    with pytest.raises(HTTPException):
        await require_connector_access()(uuid4(), user, _repo(connector), _repo(None), org_id=uuid4())


async def test_manager_reads_but_cannot_write_system_profile():
    system = SimpleNamespace(is_system=True, organization_id=None)
    await require_profile_access()(uuid4(), _user(), _repo(system), _repo(None))
    with pytest.raises(HTTPException):
        await require_profile_access(write=True)(uuid4(), _user(), _repo(system), _repo(None))


async def test_manager_cannot_write_system_profile_rules():
    system = SimpleNamespace(is_system=True, organization_id=None)
    user = _user()
    user.organization_id = None
    rule = SimpleNamespace(profile_id=uuid4())
    with pytest.raises(HTTPException):
        await require_rule_access()(uuid4(), user, _repo(rule), _repo(system), _repo(None))


def _http(peer, **headers):
    return SimpleNamespace(
        client=SimpleNamespace(host=peer), headers={k.replace("_", "-"): v for k, v in headers.items()}
    )


@pytest.mark.parametrize("request_, expected", [
    (_http("172.18.0.5", x_forwarded_for="8.8.8.8, 172.18.0.1", x_real_ip="172.18.0.1"), "8.8.8.8"),
    # El cliente antepone una IP falsa: cuenta la que añadió el proxy.
    (_http("172.18.0.5", x_forwarded_for="1.1.1.1, 8.8.8.8, 172.18.0.1"), "8.8.8.8"),
    # Sin proxy delante, las cabeceras no se creen.
    (_http("8.8.4.4", x_forwarded_for="1.1.1.1", x_real_ip="1.1.1.1"), "8.8.4.4"),
    (_http("172.18.0.5", x_forwarded_for="192.168.1.7", x_real_ip="192.168.1.7"), "192.168.1.7"),
])
def test_rate_limit_key_is_the_real_client(request_, expected):
    assert client_ip(request_) == expected
