"""Adapt application ORM models to authentication identity.

Applications retain their own mapped columns and eligibility policy.
"""

from typing import ClassVar
from uuid import UUID

from titancore.database import Model


class User(Model):
    """Supply identity methods for application account models.

    Attribute names can be overridden without replacing the account provider.
    """

    __abstract__ = True
    auth_identifier_name: ClassVar[str] = "id"
    # Names the credential column; it is not a credential itself.
    auth_password_name: ClassVar[str] = "password"  # noqa: S105

    def get_auth_identifier(self) -> str:
        """Read the mapped identifier as a JWT subject.

        Returns:
            The account identifier serialized as text.
        """
        value: object = getattr(self, self.auth_identifier_name)
        if not isinstance(value, (str, int, UUID)) or isinstance(value, bool):
            message = "Account identifiers must be strings, integers or UUIDs."
            raise TypeError(message)
        return str(value)

    def get_auth_password(self) -> str:
        """Read the mapped password hash.

        Returns:
            The encoded password supplied to the hashing service.
        """
        value: object = getattr(self, self.auth_password_name)
        if not isinstance(value, str):
            message = "Account password hashes must be strings."
            raise TypeError(message)
        return value


__all__ = ["User"]
