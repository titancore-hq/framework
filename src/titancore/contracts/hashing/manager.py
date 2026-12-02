"""Define the HashManager application contract.

Implementations own their delegated dependency boundary.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from titancore.contracts.hashing.hasher import Hasher


class HashManager(Protocol):
    """Describe public HashManager operations.

    Services resolve through application-owned contracts.
    """

    def driver(self, name: str | None = None) -> Hasher:
        """Resolve a configured password hasher.

        Args:
            name: Algorithm name or the configured default.

        Returns:
            Cached password hasher.
        """
        ...

    async def make(self, value: str) -> str:
        """Hash a password outside the event loop.

        Args:
            value: Password to hash.

        Returns:
            Encoded password hash.
        """
        ...

    async def check(self, value: str, hashed_value: str) -> bool:
        """Verify a password outside the event loop.

        Args:
            value: Candidate password.
            hashed_value: Encoded password hash.

        Returns:
            Whether the password matches.
        """
        ...

    def needs_rehash(self, hashed_value: str) -> bool:
        """Check the configured algorithm and work factors.

        Args:
            hashed_value: Stored password hash.

        Returns:
            Whether a new hash should be made after verification.
        """
        ...


__all__ = ["HashManager"]
