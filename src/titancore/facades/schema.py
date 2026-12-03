"""Expose fluent schema operations inside native migration revisions.

The facade creates no database connections or migration registry.
"""

from collections.abc import Callable, Iterable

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

    @staticmethod
    def has_table(name: str) -> bool:
        """Delegate the schema operation to the active native migration.

        Trusted table and column identifiers remain application-owned.
        """
        return Builder().has_table(name)

    @staticmethod
    def get_tables() -> list[str]:
        """Delegate the schema operation to the active native migration.

        Trusted table and column identifiers remain application-owned.
        """
        return Builder().get_tables()

    @staticmethod
    def get_column_listing(name: str) -> list[str]:
        """Delegate the schema operation to the active native migration.

        Trusted table and column identifiers remain application-owned.
        """
        return Builder().get_column_listing(name)

    @staticmethod
    def has_column(table: str, column: str) -> bool:
        """Delegate the schema operation to the active native migration.

        Trusted table and column identifiers remain application-owned.
        """
        return Builder().has_column(table, column)

    @staticmethod
    def has_columns(table: str, columns: Iterable[str]) -> bool:
        """Check whether the active migration table contains all columns.

        Args:
            table: Trusted table identifier.
            columns: Trusted column identifiers.

        Returns:
            Whether every requested column is present.
        """
        return Builder().has_columns(table, columns)

    @staticmethod
    def rename(source: str, destination: str) -> None:
        """Delegate the schema operation to the active native migration.

        Trusted table and column identifiers remain application-owned.
        """
        return Builder().rename(source, destination)

    @staticmethod
    def rename_column(table: str, source: str, destination: str) -> None:
        """Delegate the schema operation to the active native migration.

        Trusted table and column identifiers remain application-owned.
        """
        return Builder().rename_column(table, source, destination)

    @staticmethod
    def drop(name: str) -> None:
        """Delegate the schema operation to the active native migration.

        Trusted table and column identifiers remain application-owned.
        """
        return Builder().drop(name)


__all__ = ["Schema"]
