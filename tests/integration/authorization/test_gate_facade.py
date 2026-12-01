"""Exercise authorization registration through application facades.

Explicit-user authorization does not change the active request identity.
"""

from pathlib import Path

import pytest
from tests.fixtures.auth_policy import AuthPolicy
from tests.fixtures.auth_user import AuthUser
from tests.fixtures.auth_user_provider import AuthUserProvider

from titanspan import Application
from titanspan.auth import AuthServiceProvider
from titanspan.authorization import AuthorizationServiceProvider
from titanspan.config import Repository
from titanspan.contracts.auth import UserProvider
from titanspan.facades import Auth, Gate
from titanspan.hashing import HashingServiceProvider

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


async def test_gate_and_auth_facades(tmp_path: Path) -> None:
    """Resolve configured services and forward authorization operations.

    The guard retains guest identity outside an explicit user scope.
    """
    app = Application(tmp_path)
    app.instance(
        Repository, Repository({"auth": {"jwt": {"secret": "a" * 32}}})
    )
    user = AuthUser("1", "", "", admin=True)
    app.instance(UserProvider, AuthUserProvider([user]))
    app.register(HashingServiceProvider())
    app.register(AuthServiceProvider())
    app.register(AuthorizationServiceProvider())
    async with app:
        guard = await Auth.guard()
        token = await Auth.login(user)
        assert await Auth.authenticate(token) is user
        gate = await Gate.manager()

        def allowed(_user: object) -> bool:
            """Allow a test ability through the facade.

            Args:
                _user: Account selected by the gate.

            Returns:
                True for this ability.
            """
            return True

        assert await Gate.define("view", allowed) is gate
        await Gate.policy(AuthUser, AuthPolicy())
        assert (await Gate.for_user(user)).for_user(user) is not gate
        assert not await Gate.allows("create", AuthUser)
        assert await Gate.denies("create", AuthUser)
        with guard.using(user):
            assert await Gate.allows("create", AuthUser)
            assert await Auth.id() == "1"
            assert await Auth.check()
        assert await Auth.user() is None
    with pytest.raises(RuntimeError, match="no active application"):
        await Auth.guard()
    with pytest.raises(RuntimeError, match="no active application"):
        await Gate.manager()


async def test_invalid_authentication_configuration(tmp_path: Path) -> None:
    """Reject invalid JWT settings through application service resolution.

    The container can still shut down after a configuration failure.
    """
    app = Application(tmp_path)
    app.instance(Repository, Repository({"auth": {"jwt": []}}))
    app.instance(UserProvider, AuthUserProvider([]))
    app.register(HashingServiceProvider())
    app.register(AuthServiceProvider())
    async with app:
        with pytest.raises(TypeError, match="must be a mapping"):
            await Auth.guard()
