"""Describe application-owned account retrieval.

Database queries and account availability rules remain with the application.
"""

from collections.abc import Mapping
from typing import Protocol

from titanspan.contracts.auth.authenticatable import Authenticatable


class UserProvider(Protocol):
    """Retrieve eligible accounts for token and credential authentication.

    Return None for missing or unavailable accounts.
    """

    async def retrieve_by_id(self, identifier: str) -> Authenticatable | None:
        """Retrieve an eligible account by its token subject.

        Args:
            identifier: Stable account identifier.

        Returns:
            Eligible account or None.
        """
        ...

    async def retrieve_by_credentials(
        self, credentials: Mapping[str, object]
    ) -> Authenticatable | None:
        """Retrieve an eligible account using application login fields.

        Args:
            credentials: Application-owned login fields.

        Returns:
            Eligible account or None. The guard validates its password.
        """
        ...


__all__ = ["UserProvider"]
