"""Expose the application-owned hashing facade.

Facade calls resolve services from the current application scope.
"""

from titanspan.contracts.hashing import Hasher, HashManager
from titanspan.facades.app import App


class Hash:
    """Forward operations to the active hashing service.

    The application container owns service lifetime and configuration.
    """

    @classmethod
    async def manager(cls) -> HashManager:
        """Resolve the active application manager.

        Returns:
            Application-owned manager.
        """
        app = App.scoped_application() or App.current_application()
        if app is None:
            message = "Hash service is not configured."
            raise RuntimeError(message)
        return await app.get(HashManager)

    @classmethod
    async def driver(cls, name: str | None = None) -> Hasher:
        """Resolve a named password hashing driver.

        Args:
            name: Driver name or the configured default.

        Returns:
            Password hasher.
        """
        return (await cls.manager()).driver(name)

    @classmethod
    async def make(cls, value: str) -> str:
        """Hash a password outside the event loop.

        Args:
            value: Password to hash.

        Returns:
            Encoded password hash.
        """
        return await (await cls.manager()).make(value)

    @classmethod
    async def check(cls, value: str, hashed_value: str) -> bool:
        """Verify a password outside the event loop.

        Args:
            value: Candidate password.
            hashed_value: Encoded password hash.

        Returns:
            Whether the password matches.
        """
        return await (await cls.manager()).check(value, hashed_value)

    @classmethod
    async def needs_rehash(cls, hashed_value: str) -> bool:
        """Check the configured algorithm and work factors.

        Args:
            hashed_value: Stored password hash.

        Returns:
            Whether a new hash should be made after verification.
        """
        return (await cls.manager()).needs_rehash(hashed_value)


__all__ = ["Hash"]
