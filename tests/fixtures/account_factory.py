"""Define account data for factory and auth integration boundaries.

No password value represents an actual user credential.
"""

from uuid import uuid4

from tests.fixtures.maintenance_account import MaintenanceAccount

from titancore.database.factories import Factory


class AccountFactory(Factory[MaintenanceAccount]):
    """Declare fresh account fixture defaults.

    Native ORM construction and persistence remain framework-owned.
    """

    model = MaintenanceAccount

    def definition(self) -> dict[str, object]:
        """Return independent disabled account attributes.

        Returns:
            Safe non-production defaults.
        """
        return {
            "email": uuid4().hex + "@example.test",
            "password": "encoded",  # pragma: allowlist secret
            "active": False,
        }


__all__ = ["AccountFactory"]
