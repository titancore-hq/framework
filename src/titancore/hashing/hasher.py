"""Hash and verify passwords using established password hashing libraries.

Encoded hashes include the algorithm and its work parameters.
"""

import re

import bcrypt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from titancore.contracts.hashing.hasher import Hasher as HasherContract

MIN_BCRYPT_ROUNDS = 4
MAX_BCRYPT_ROUNDS = 31


class Hasher(HasherContract):
    """Hash passwords using Argon2id or bcrypt.

    The configured driver determines the algorithm for new hashes.
    """

    def __init__(self, driver: str = "argon2id", *, rounds: int = 12) -> None:
        """Configure the algorithm for newly generated hashes.

        Args:
            driver: Either argon2id or bcrypt.
            rounds: bcrypt logarithmic work factor.
        """
        if driver not in {"argon2id", "bcrypt"}:
            message = f"Unknown hashing driver: {driver}"
            raise ValueError(message)
        if (
            driver == "bcrypt"
            and not MIN_BCRYPT_ROUNDS <= rounds <= MAX_BCRYPT_ROUNDS
        ):
            message = "bcrypt rounds must be between 4 and 31."
            raise ValueError(message)
        self._driver = driver
        self._rounds = rounds
        self._argon = PasswordHasher()

    def make(self, value: str) -> str:
        """Produce a salted password hash.

        Args:
            value: Password to hash.

        Returns:
            Encoded password hash.
        """
        if self._driver == "bcrypt":
            return bcrypt.hashpw(
                value.encode(), bcrypt.gensalt(rounds=self._rounds)
            ).decode()
        return self._argon.hash(value)

    def check(self, value: str, hashed_value: str) -> bool:
        """Verify a password against an encoded hash.

        Args:
            value: Candidate password.
            hashed_value: Encoded password hash.

        Returns:
            Whether the candidate matches.
        """
        if hashed_value.startswith(("$2a$", "$2b$", "$2y$")):
            try:
                return bcrypt.checkpw(value.encode(), hashed_value.encode())
            except ValueError:
                return False
        try:
            return self._argon.verify(hashed_value, value)
        except (InvalidHashError, VerificationError, UnicodeError):
            return False

    def needs_rehash(self, hashed_value: str) -> bool:
        """Determine whether a stored hash uses the configured parameters.

        Args:
            hashed_value: Encoded password hash.

        Returns:
            Whether the password should be hashed again.
        """
        if self._driver == "bcrypt":
            match = re.fullmatch(
                r"\$2[aby]\$(\d{2})\$[./A-Za-z0-9]{53}", hashed_value
            )
            return match is None or int(match[1]) != self._rounds
        try:
            return self._argon.check_needs_rehash(hashed_value)
        except (InvalidHashError, UnicodeError):
            return True


__all__ = ["Hasher"]
