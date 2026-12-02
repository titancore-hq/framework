"""Verify the auth provider composes gates and application ability callbacks.

The separate authorization provider is unnecessary for normal composition.
"""

from pathlib import Path
from typing import cast

import pytest
from tests.fixtures.auth_user import AuthUser
from tests.fixtures.auth_user_provider import AuthUserProvider

from titancore import Application
from titancore.auth import AuthServiceProvider
from titancore.config import Repository
from titancore.contracts.auth import Authenticatable, UserProvider
from titancore.contracts.authorization import Gate
from titancore.foundation.bootstrap import default_bootstrappers
from titancore.hashing import HashingServiceProvider

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


async def test_auth_provider_loads_application_abilities(
    tmp_path: Path,
) -> None:
    """Resolve gates through auth and retain application-owned decisions.

    Args:
        tmp_path: Isolated application root.
    """
    application = Application(tmp_path)
    application.bootstrap_with(default_bootstrappers())
    config = cast("Repository", application.make(Repository))
    config.set("auth.jwt.secret", "a" * 32)

    def allowed(user: Authenticatable) -> bool:
        """Apply a trusted application ability.

        Args:
            user: Server-resolved identity.

        Returns:
            Whether this fixture account is allowed.
        """
        return user.get_auth_identifier() == "1"

    config.set("auth.abilities", {"read": allowed})
    application.instance(UserProvider, AuthUserProvider([]))
    application.register(HashingServiceProvider(), AuthServiceProvider())
    async with application:
        gate = await application.get(Gate)
        user = AuthUser("1", "user@example.test", "encoded")
        assert await gate.for_user(user).allows("read")
        assert not await gate.allows("read")


@pytest.mark.parametrize("abilities", [[], {"invalid": True}])
async def test_auth_rejects_invalid_ability_configuration(
    tmp_path: Path, abilities: object
) -> None:
    """Reject invalid declarations before an authorization decision.

    Args:
        tmp_path: Isolated application root.
        abilities: Invalid mapping or callback.
    """
    application = Application(tmp_path)
    application.bootstrap_with(default_bootstrappers())
    config = cast("Repository", application.make(Repository))
    config.set("auth.jwt.secret", "a" * 32)
    config.set("auth.abilities", abilities)
    application.instance(UserProvider, AuthUserProvider([]))
    application.register(HashingServiceProvider(), AuthServiceProvider())
    async with application:
        with pytest.raises(TypeError, match="Auth abilit"):
            await application.get(Gate)
