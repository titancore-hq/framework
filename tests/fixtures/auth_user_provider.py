"""Provide deterministic account retrieval for authentication tests.

The provider retains the same contract used by application databases.
"""

from collections.abc import Mapping

from tests.fixtures.auth_user import AuthUser


class AuthUserProvider:
    """Look up eligible test accounts.

    Tests can remove accounts to verify token eligibility checks.
    """

    def __init__(self, users: list[AuthUser]) -> None:
        """Retain the account collection.

        Args:
            users: Mutable collection of eligible accounts.
        """
        self.users = users
        self.credentials: Mapping[str, object] = {}

    async def retrieve_by_id(self, identifier: str) -> AuthUser | None:
        """Retrieve an account by identifier.

        Args:
            identifier: Stable account identifier.

        Returns:
            Matching eligible account or None.
        """
        return next((u for u in self.users if u.identifier == identifier), None)

    async def retrieve_by_credentials(
        self, credentials: Mapping[str, object]
    ) -> AuthUser | None:
        """Retrieve an account by its login email.

        Args:
            credentials: Login fields forwarded by the guard.

        Returns:
            Matching account or None.
        """
        self.credentials = credentials
        return next(
            (u for u in self.users if u.email == credentials.get("email")), None
        )
