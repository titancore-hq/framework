"""Provide an account fixture with the authentication contract.

The fixture keeps database mechanics outside guard tests.
"""

from dataclasses import dataclass


@dataclass
class AuthUser:
    """Represent an account returned by the test user provider.

    Passwords are encoded by the real hashing module.
    """

    identifier: str
    email: str
    password: str
    admin: bool = False

    def get_auth_identifier(self) -> str:
        """Return the fixture account identifier.

        Token subjects use the same stable value.
        """
        return self.identifier

    def get_auth_password(self) -> str:
        """Return the encoded fixture password.

        The guard verifies candidates through its hashing service.
        """
        return self.password
