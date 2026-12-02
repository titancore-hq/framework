"""Provide fluent modifiers over SQLAlchemy column declarations.

The owning blueprint delegates execution to Alembic.
"""

from typing import Self

from sqlalchemy import Column, DefaultClause, ForeignKey, func, text


class ColumnDefinition:
    """Modify one native column without compiling SQL.

    Foreign-key defaults follow conventional integer account identifiers.
    """

    def __init__(self, column: Column[object]) -> None:
        """Retain the column owned by its blueprint.

        Args:
            column: Native SQLAlchemy column declaration.
        """
        self.column = column
        self.indexed = False
        self.changed = False
        self.default_is_set = False
        self._foreign: ForeignKey | None = None

    def nullable(self, value: bool = True) -> Self:
        """Set whether this column accepts null values.

        Args:
            value: Whether null is permitted.
        """
        self.column.nullable = value
        return self

    def default(self, value: str | int | bool | None) -> Self:
        """Set a native, quoted server default.

        Args:
            value: Literal default owned by the migration.
        """
        self.default_is_set = True
        if value is None:
            self.column.server_default = None
            return self
        rendered = str(value).lower() if isinstance(value, bool) else str(value)
        self.column.server_default = DefaultClause(
            text(rendered) if isinstance(value, (int, bool)) else rendered
        )
        return self

    def use_current(self) -> Self:
        """Use the database timestamp as a server default.

        SQLAlchemy owns expression compilation.
        """
        self.default_is_set = True
        self.column.server_default = DefaultClause(func.now())
        return self

    def change(self) -> Self:
        """Alter an existing column rather than adding a new one.

        Alembic applies the requested native type, nullability and default.
        """
        self.changed = True
        return self

    def primary(self) -> Self:
        """Mark the column as a non-null primary key.

        SQLAlchemy owns constraint generation.
        """
        self.column.primary_key = True
        self.column.nullable = False
        return self

    def unique(self) -> Self:
        """Request a native single-column uniqueness constraint.

        SQLAlchemy owns constraint generation.
        """
        self.column.unique = True
        return self

    def index(self) -> Self:
        """Request an index when the blueprint executes.

        Alembic owns index creation.
        """
        self.indexed = True
        return self

    def constrained(self, table: str, column: str = "id") -> Self:
        """Attach a conventional foreign key.

        Args:
            table: Referenced table name.
            column: Referenced key name.
        """
        self._foreign = ForeignKey(f"{table}.{column}")
        self.column.append_foreign_key(self._foreign)
        return self

    def cascade_on_delete(self) -> Self:
        """Cascade deletion through an already declared foreign key.

        A missing referenced key is a declaration error.
        """
        if self._foreign is None:
            message = "Declare constrained() before cascade_on_delete()."
            raise ValueError(message)
        self._foreign.ondelete = "CASCADE"
        return self


__all__ = ["ColumnDefinition"]
