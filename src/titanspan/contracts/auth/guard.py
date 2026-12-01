"""Describe application auth operations.

The contract keeps application code independent of the concrete service.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Mapping
    from contextlib import AbstractContextManager

    from titanspan.contracts.auth.authenticatable import Authenticatable


class Guard(Protocol):
    """Expose the supported auth API.

    Application providers own concrete service composition.
    """

    async def attempt(self, credentials: Mapping[str, object]) -> str | None:
        """Verify credentials and issue an access token on success.

        Args:
            credentials: Login fields including a plain password.

        Returns:
            Access token or None for invalid credentials.
        """
        ...

    def login(self, user: Authenticatable) -> str:
        """Issue a token for an account already verified by the application.

        Args:
            user: Account whose authentication the caller has established.

        Returns:
            Signed access token.
        """
        ...

    async def authenticate(self, token: str) -> Authenticatable:
        """Validate an access token and reload its eligible account.

        Args:
            token: Encoded bearer token.

        Returns:
            Eligible account.

        Raises:
            AuthenticationError: If the token or account is invalid.
        """
        ...

    def user(self) -> Authenticatable | None:
        """Return the account selected for this execution context.

        Outside an authenticated request the result is None.
        """
        ...

    def id(self) -> str | None:
        """Return the current account identifier.

        Guests have no identifier.
        """
        ...

    def check(self) -> bool:
        """Determine whether this context has an authenticated account.

        Merely issuing or decoding a token does not select an account.
        """
        ...

    def using(self, user: Authenticatable) -> AbstractContextManager[None]:
        """Select one authenticated account for an execution scope.

        Args:
            user: Account to expose within the scope.

        Yields:
            Control to the authenticated operation.
        """
        ...


__all__ = ["Guard"]
