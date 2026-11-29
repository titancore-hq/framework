"""Expose password operations through the active application.

The native Argon2 service owns hashing rules.
"""

from titanspan.container.injection import current_scope
from titanspan.facades.app import App
from titanspan.hashing import PasswordHasher


class Hash:
    """Access the configured password hasher.

    Hashing and verification are asynchronous.
    """

    @staticmethod
    async def make(password: str) -> str:
        """Generate a salted password hash.

        The configured hasher manages the algorithm.
        """
        return await (await App.make(PasswordHasher)).make(password)

    @staticmethod
    async def check(password: str, hashed: str) -> bool:
        """Verify a password using its stored hash.

        A rejected password returns False.
        """
        return await (await App.make(PasswordHasher)).check(password, hashed)

    @staticmethod
    def needs_rehash(hashed: str) -> bool:
        """Check the parameters of a verified hash.

        Use this result to decide whether to upgrade the stored hash.
        """
        return (
            current_scope().native.get_sync(PasswordHasher).needs_rehash(hashed)
        )
