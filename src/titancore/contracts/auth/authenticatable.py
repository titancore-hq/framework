"""Describe application-owned account identity.

Applications adapt their existing models to this small contract.
"""

from typing import Protocol


class Authenticatable(Protocol):
    """Expose the identity and stored password used by authentication.

    Password values are encoded hashes from the hashing service.
    """

    def get_auth_identifier(self) -> str:
        """Return the stable account identifier.

        The identifier is serialized into the token subject.
        """
        ...

    def get_auth_password(self) -> str:
        """Return the stored password hash.

        Authentication compares candidates through the hashing service.
        """
        ...


__all__ = ["Authenticatable"]
