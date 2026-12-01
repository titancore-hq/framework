"""Verify explicit ability decisions and model policy dispatch.

Guests and undefined abilities are denied by default.
"""

import pytest
from tests.fixtures.auth_policy import AuthPolicy
from tests.fixtures.auth_user import AuthUser

from titanspan.authorization import Gate
from titanspan.authorization.exceptions import AuthorizationError

pytestmark = [pytest.mark.unit, pytest.mark.anyio]


async def test_abilities_and_explicit_users() -> None:
    """Evaluate synchronous and asynchronous abilities.

    Explicit-user gates share application registrations.
    """
    user = AuthUser("1", "", "")
    gate = Gate(lambda: None)

    def allowed(_user: object) -> bool:
        """Allow the action for the selected account.

        Args:
            _user: Account supplied by the gate.

        Returns:
            True for this ability.
        """
        return True

    gate.define("view", allowed)
    assert not await gate.allows("view")
    selected = gate.for_user(user)
    assert await selected.allows("view")
    assert not await selected.denies("view")
    assert await selected.denies("missing")
    assert not await selected.allows("_private")

    async def denied(_user: object) -> bool:
        """Deny an action from an asynchronous callback.

        Args:
            _user: Account supplied by the gate.

        Returns:
            False for this ability.
        """
        return False

    selected.define("denied", denied)
    assert await selected.denies("denied")
    await selected.authorize("view")
    with pytest.raises(AuthorizationError):
        await selected.authorize("denied")


async def test_model_policy_dispatch() -> None:
    """Dispatch instance and class abilities to registered policy methods.

    Missing methods and unregistered model types remain denied.
    """
    user = AuthUser("1", "", "", admin=True)
    other = AuthUser("2", "", "")
    gate = Gate(lambda: user)
    assert gate.policy(AuthUser, AuthPolicy()) is gate
    assert await gate.allows("update", user)
    assert not await gate.allows("update", other)
    assert await gate.allows("create", AuthUser)
    assert not await gate.allows("missing", user)
    assert not await gate.allows("missing", object())
