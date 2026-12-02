"""Expose fluent schema operations inside native migration revisions.

The facade creates no database connections or migration registry.
"""

from collections.abc import Callable

from titancore.database.schema import Blueprint, Builder


class Schema:
    """Delegate schema calls to the active Alembic operation context.

    Schema callbacks execute within the migration's native transaction.
    """

    @staticmethod
    def create(name: str, callback: Callable[[Blueprint], object]) -> None:
        """Create a table using the active migration.

        Args:
            name: Trusted table identifier.
            callback: Application schema declaration.
        """
        Builder().create(name, callback)

    @staticmethod
    def table(name: str, callback: Callable[[Blueprint], object]) -> None:
        """Alter an existing table using the active migration.

        Args:
            name: Existing table identifier.
            callback: Application alteration declaration.
        """
        Builder().table(name, callback)

    @staticmethod
    def drop_if_exists(name: str) -> None:
        """Drop a table using the active migration.

        Args:
            name: Trusted table identifier.
        """
        Builder().drop_if_exists(name)


__all__ = ["Schema"]
