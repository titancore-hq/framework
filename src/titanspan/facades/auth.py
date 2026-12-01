"""Expose application auth through a thin facade.

The current application owns service resolution and request context.
"""

from __future__ import annotations

from asyncio import to_thread
from typing import TYPE_CHECKING

from titanspan.contracts.auth.guard import Guard as GuardContract
from titanspan.facades.app import App

if TYPE_CHECKING:
    from collections.abc import Mapping

    from titanspan.contracts.auth.authenticatable import Authenticatable


class Auth:
    """Forward operations to the selected application service.

    Facade calls retain application and request scope.
    """

    @classmethod
    async def guard(cls) -> GuardContract:
        """Resolve the application-owned service.

        Returns:
            Configured authentication or authorization service.
        """
        app = App.scoped_application() or App.current_application()
        if app is None:
            message = "Auth service is not configured."
            raise RuntimeError(message)
        return await app.get(GuardContract)

    @classmethod
    async def attempt(cls, credentials: Mapping[str, object]) -> str | None:
        """Verify credentials and issue an access token on success.

        Args:
            credentials: Login fields including a plain password.

        Returns:
            Access token or None for invalid credentials.
        """
        return await (await cls.guard()).attempt(credentials)

    @classmethod
    async def login(cls, user: Authenticatable) -> str:
        """Issue a token for an account already verified by the application.

        Args:
            user: Account whose authentication the caller has established.

        Returns:
            Signed access token.
        """
        return await to_thread((await cls.guard()).login, user)

    @classmethod
    async def authenticate(cls, token: str) -> Authenticatable:
        """Validate an access token and reload its eligible account.

        Args:
            token: Encoded bearer token.

        Returns:
            Eligible account.

        Raises:
            AuthenticationError: If the token or account is invalid.
        """
        return await (await cls.guard()).authenticate(token)

    @classmethod
    async def user(cls) -> Authenticatable | None:
        """Return the account selected for this execution context.

        Outside an authenticated request the result is None.
        """
        return (await cls.guard()).user()

    @classmethod
    async def id(cls) -> str | None:
        """Return the current account identifier.

        Guests have no identifier.
        """
        return (await cls.guard()).id()

    @classmethod
    async def check(cls) -> bool:
        """Determine whether this context has an authenticated account.

        Merely issuing or decoding a token does not select an account.
        """
        return (await cls.guard()).check()


__all__ = ["Auth"]
