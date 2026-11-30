"""Expose synchronous and asynchronous password hash operations.

The active Dishka scope owns the application's selected Hasher.
"""

from titanspan.container.injection import current_scope
from titanspan.contracts.hashing import Hasher, HashMetadata, HashVerification
from titanspan.facades.app import App


class Hash:
    """Provide explicit operations through the active application service.

    Synchronous operations run blocking work; async methods use AnyIO workers.
    """

    @staticmethod
    def make(password: str) -> str:
        """Generate a password hash using the active driver's sync API.

        Args:
            password: Exact password text without caller-visible coercion.

        Returns:
            Encoded hash containing a dependency-generated random salt.
        """
        return current_scope().native.get_sync(Hasher).make(password)

    @staticmethod
    async def make_async(password: str) -> str:
        """Generate a hash without blocking the current event loop.

        Args:
            password: Exact password text.

        Returns:
            Encoded hash containing a dependency-generated random salt.
        """
        hasher = await App.make(Hasher)
        return await hasher.make_async(password)

    @staticmethod
    def check(password: str, hashed: str) -> bool:
        """Check one candidate synchronously against a supported hash.

        Args:
            password: Candidate password text.
            hashed: Stored encoded hash.

        Returns:
            Whether the exact candidate matches.
        """
        return current_scope().native.get_sync(Hasher).check(password, hashed)

    @staticmethod
    async def check_async(password: str, hashed: str) -> bool:
        """Check a password without blocking the current event loop.

        Args:
            password: Candidate password text.
            hashed: Stored encoded hash.

        Returns:
            Whether the exact candidate matches.
        """
        hasher = await App.make(Hasher)
        return await hasher.check_async(password, hashed)

    @staticmethod
    def needs_rehash(hashed: str) -> bool:
        """Check whether a recognized hash needs current work factors.

        Args:
            hashed: Stored encoded hash.

        Returns:
            Whether replacement is recommended after successful verify.
        """
        return current_scope().native.get_sync(Hasher).needs_rehash(hashed)

    @staticmethod
    def inspect(hashed: str) -> HashMetadata | None:
        """Read the supported algorithm and cost fields of an encoded hash.

        Args:
            hashed: Stored encoded hash.

        Returns:
            Hash metadata, or None for malformed or unsupported encodings.
        """
        return current_scope().native.get_sync(Hasher).inspect(hashed)

    @staticmethod
    def verify_and_rehash(
        password: str,
        hashed: str,
    ) -> HashVerification:
        """Verify a password and return any stronger replacement hash.

        Args:
            password: Candidate password text.
            hashed: Stored encoded hash.

        Returns:
            Verification status and an optional replacement to persist.
        """
        return (
            current_scope()
            .native.get_sync(Hasher)
            .verify_and_rehash(
                password,
                hashed,
            )
        )

    @staticmethod
    async def verify_and_rehash_async(
        password: str,
        hashed: str,
    ) -> HashVerification:
        """Verify and upgrade a hash without blocking the event loop.

        Args:
            password: Candidate password text.
            hashed: Stored encoded hash.

        Returns:
            Verification status and an optional replacement to persist.
        """
        hasher = await App.make(Hasher)
        return await hasher.verify_and_rehash_async(password, hashed)


__all__ = ["Hash"]
