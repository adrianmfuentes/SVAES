"""El login no debe revelar si una cuenta existe, está inactiva o bloqueada."""
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from features.identity.application.authentication.authenticate_user import AuthenticateUser
from shared.domain.exceptions import ValidationError


async def _error(password_ok=False, **user_fields) -> str:
    fields = {"is_active": True, "locked_until": None, "failed_login_attempts": 0, **user_fields}
    repo = AsyncMock()
    repo.get_by_email.return_value = MagicMock(**fields)
    hasher = MagicMock()
    hasher.verify_password.return_value = password_ok
    use_case = AuthenticateUser(repo, MagicMock(), hasher, audit_logger=MagicMock())
    with pytest.raises(ValidationError) as error:
        await use_case.execute("a@test.com", "Password1")
    return error.value.message


def _locked():
    return datetime.now(timezone.utc) + timedelta(minutes=10)


@pytest.mark.parametrize("fields", [
    {"is_active": False},
    {"locked_until": _locked()},
    {"failed_login_attempts": 5},
])
async def test_wrong_password_gets_the_generic_error(fields):
    assert await _error(**fields) == "Credenciales inválidas"


async def test_locked_account_does_not_confirm_a_correct_password():
    assert await _error(password_ok=True, locked_until=_locked()) == "Credenciales inválidas"


async def test_inactive_account_is_told_only_after_a_correct_password():
    assert await _error(password_ok=True, is_active=False) == "Usuario inactivo"
