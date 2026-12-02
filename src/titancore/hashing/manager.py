"""Manage configured password hashing drivers.

CPU-intensive operations run in worker threads.
"""

from asyncio import to_thread
from collections.abc import Mapping

from titancore.config import Repository
from titancore.contracts.hashing.manager import (
    HashManager as HashManagerContract,
)
from titancore.hashing.hasher import Hasher


class HashManager(HashManagerContract):
    """Resolve configured hashing algorithms.

    Drivers are cached for the application lifetime.
    """

    def __init__(
        self, configuration: Mapping[str, object] | None = None
    ) -> None:
        """Read the default algorithm and work factors.

        Args:
            configuration: Hashing settings from application configuration.
        """
        self._configuration = Repository(configuration)
        self._default = self._configuration.string("driver", "argon2id")
        self._drivers: dict[str, Hasher] = {}

    def driver(self, name: str | None = None) -> Hasher:
        """Resolve a configured password hasher.

        Args:
            name: Algorithm name or the configured default.

        Returns:
            Cached password hasher.
        """
        selected = self._default if name is None else name
        if selected not in self._drivers:
            self._drivers[selected] = Hasher(
                selected,
                rounds=(
                    self._configuration.integer("rounds", 12)
                    if selected == "bcrypt"
                    else 12
                ),
            )
        return self._drivers[selected]

    async def make(self, value: str) -> str:
        """Hash a password outside the event loop.

        Args:
            value: Password to hash.

        Returns:
            Encoded password hash.
        """
        return await to_thread(self.driver().make, value)

    async def check(self, value: str, hashed_value: str) -> bool:
        """Verify a password outside the event loop.

        Args:
            value: Candidate password.
            hashed_value: Encoded password hash.

        Returns:
            Whether the password matches.
        """
        return await to_thread(self.driver().check, value, hashed_value)

    def needs_rehash(self, hashed_value: str) -> bool:
        """Check the configured algorithm and work factors.

        Args:
            hashed_value: Stored password hash.

        Returns:
            Whether a new hash should be made after verification.
        """
        return self.driver().needs_rehash(hashed_value)


__all__ = ["HashManager"]
