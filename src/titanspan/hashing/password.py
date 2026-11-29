"""Use pwdlib for recommended Argon2 password hashing.

Expensive operations run through AnyIO's worker-thread integration.
"""

from anyio import to_thread
from pwdlib import PasswordHash
from pwdlib.exceptions import HashVerificationError, UnknownHashError
from pwdlib.hashers.argon2 import Argon2Hasher


class PasswordHasher:
    """Hash and verify application passwords.

    The native hasher uses Argon2 defaults recommended by pwdlib.
    """

    def __init__(self) -> None:
        """Create an application-owned native password hasher.

        The same settings inform the rehash check.
        """
        self._argon2 = Argon2Hasher()
        self._native = PasswordHash((self._argon2,))

    async def make(self, password: str) -> str:
        """Generate an encoded password hash.

        Pwdlib supplies a fresh random salt.
        """
        return await to_thread.run_sync(self._native.hash, password)

    async def check(self, password: str, hashed: str) -> bool:
        """Verify a password against a stored hash.

        Invalid hashes fail closed.
        """
        try:
            return await to_thread.run_sync(
                self._native.verify, password, hashed
            )
        except (HashVerificationError, UnknownHashError):
            return False

    def needs_rehash(self, hashed: str) -> bool:
        """Check whether the hash uses current Argon2 parameters.

        Call after successful password verification.
        """
        return self._argon2.check_needs_rehash(hashed)
