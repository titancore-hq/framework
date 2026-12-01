"""Define the Hasher application contract.

Implementations own their delegated dependency boundary.
"""

from __future__ import annotations

from typing import Protocol


class Hasher(Protocol):
    """Describe public Hasher operations.

    Services resolve through application-owned contracts.
    """

    def make(self, value: str) -> str:
        """Produce a salted password hash.

        Args:
            value: Password to hash.

        Returns:
            Encoded password hash.
        """
        ...

    def check(self, value: str, hashed_value: str) -> bool:
        """Verify a password against an encoded hash.

        Args:
            value: Candidate password.
            hashed_value: Encoded password hash.

        Returns:
            Whether the candidate matches.
        """
        ...

    def needs_rehash(self, hashed_value: str) -> bool:
        """Determine whether a stored hash uses the configured parameters.

        Args:
            hashed_value: Encoded password hash.

        Returns:
            Whether the password should be hashed again.
        """
        ...


__all__ = ["Hasher"]
