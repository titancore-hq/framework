"""Verify credential checks and scoped account identity.

Authentication composes the real hashing and token implementations.
"""

from asyncio import gather, sleep

import pytest
from tests.fixtures.auth_user import AuthUser
from tests.fixtures.auth_user_provider import AuthUserProvider

from titancore.auth import JWT, JWTGuard
from titancore.auth.exceptions import AuthenticationError
from titancore.hashing import HashManager

pytestmark = [pytest.mark.unit, pytest.mark.anyio]
VALID_CREDENTIAL = "password"  # pragma: allowlist secret
INVALID_CREDENTIAL = "wrong"  # pragma: allowlist secret


async def test_credentials_and_account_eligibility() -> None:
    """Issue tokens only after verifying the account password.

    Token authentication reloads account eligibility on every call.
    """
    hashing = HashManager({"driver": "bcrypt", "rounds": 4})
    user = AuthUser(
        "1", "user@example.test", await hashing.make(VALID_CREDENTIAL)
    )
    users = AuthUserProvider([user])
    guard = JWTGuard(JWT({"secret": "a" * 32}), users, hashing)
    assert await guard.attempt({"email": user.email}) is None
    assert (
        await guard.attempt({"email": "missing", "password": VALID_CREDENTIAL})
        is None
    )
    assert (
        await guard.attempt(
            {"email": user.email, "password": INVALID_CREDENTIAL}
        )
        is None
    )
    token = await guard.attempt(
        {"email": user.email, "password": VALID_CREDENTIAL}
    )
    assert isinstance(token, str)
    assert "password" not in users.credentials
    assert await guard.authenticate(token) is user
    assert guard.user() is None
    assert guard.id() is None
    assert not guard.check()
    with guard.using(user):
        assert guard.user() is user
        assert guard.id() == "1"
        assert guard.check()
    assert (
        await guard.attempt({"email": "missing", "password": "x" * 73}) is None
    )
    assert (
        await guard.attempt({"email": user.email, "password": "x" * 73}) is None
    )
    users.users.clear()
    with pytest.raises(AuthenticationError):
        await guard.authenticate(token)


async def test_identity_context_is_nested_and_concurrent() -> None:
    """Keep concurrent and nested user scopes isolated.

    Exceptions restore the enclosing account selection.
    """
    hashing = HashManager()
    users = [AuthUser(str(i), "", "") for i in range(2)]
    guard = JWTGuard(
        JWT({"secret": "a" * 32}), AuthUserProvider(users), hashing
    )

    async def scoped(user: AuthUser) -> str | None:
        """Read the selected identity across an asynchronous boundary.

        Args:
            user: Account selected for this task.

        Returns:
            The same scoped account identifier.
        """
        with guard.using(user):
            await sleep(0)
            message = "restore"
            with (
                pytest.raises(RuntimeError, match="restore"),
                guard.using(users[1]),
            ):
                raise RuntimeError(message)
            return guard.id()

    # Each coroutine owns the identity it selects through context variables.
    result = await gather(*(scoped(user) for user in users))
    assert result == ["0", "1"]
    assert guard.user() is None
