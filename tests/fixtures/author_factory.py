"""Provide reusable application-owned author defaults.

The framework composes state and persistence.
"""

from tests.fixtures.database_models import Author

from titancore.database.factories import Factory


class AuthorFactory(Factory[Author]):
    """Declare native author fixture attributes.

    Each definition call returns a fresh mapping.
    """

    model = Author

    def definition(self) -> dict[str, object]:
        """Return native constructor attributes.

        Returns:
            Independent author defaults.
        """
        return {"name": "default"}
