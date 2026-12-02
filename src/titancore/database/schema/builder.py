"""Execute table declarations through Alembic operations.

SQLAlchemy and Alembic retain all DDL and transaction semantics.
"""

from collections.abc import Callable
from typing import cast

from alembic import op
from alembic.operations import Operations
from sqlalchemy import CheckConstraint, UniqueConstraint

from titancore.database.schema.blueprint import Blueprint


class Builder:
    """Adapt schema declarations to the active native migration context.

    An explicit operations object also supports offline PostgreSQL compilation.
    """

    def __init__(self, operations: Operations | None = None) -> None:
        """Select the active or explicitly supplied native operation context.

        Args:
            operations: Optional native Alembic operation context.
        """
        self._operations = operations or cast("Operations", op)

    def create(
        self, name: str, callback: Callable[[Blueprint], object]
    ) -> None:
        """Create a table and its indexes from an application declaration.

        Args:
            name: Trusted table identifier.
            callback: Fluent table declaration.
        """
        blueprint = Blueprint(name)
        callback(blueprint)
        self._operations.create_table(
            name,
            *(item.column for item in blueprint.columns),
            *(
                UniqueConstraint(*columns)
                for columns in blueprint.unique_constraints
            ),
            *(
                CheckConstraint(expression)
                for expression in blueprint.check_constraints
            ),
        )
        self._indexes(blueprint)

    def table(self, name: str, callback: Callable[[Blueprint], object]) -> None:
        """Apply additions and removals to an existing table.

        Args:
            name: Existing table identifier.
            callback: Fluent alteration declaration.
        """
        blueprint = Blueprint(name)
        callback(blueprint)
        for item in blueprint.columns:
            if item.changed:
                default = item.column.server_default
                self._operations.alter_column(
                    name,
                    str(item.column.name),
                    type_=item.column.type,
                    nullable=item.column.nullable,
                    server_default=default if item.default_is_set else False,
                )
            else:
                self._operations.add_column(name, item.column)
            if item.column.unique:
                self._operations.create_unique_constraint(
                    None, name, [str(item.column.name)]
                )
            if item.column.primary_key and not item.changed:
                self._operations.create_primary_key(
                    None, name, [str(item.column.name)]
                )
        for column in blueprint.dropped_columns:
            self._operations.drop_column(name, column)
        for columns in blueprint.unique_constraints:
            self._operations.create_unique_constraint(None, name, list(columns))
        for expression in blueprint.check_constraints:
            self._operations.create_check_constraint(None, name, expression)
        self._indexes(blueprint)

    def _indexes(self, blueprint: Blueprint) -> None:
        """Create explicit and column-level indexes through Alembic.

        Args:
            blueprint: Completed native declarations.
        """
        indexes = list(blueprint.indexes)
        indexes.extend(
            (None, [str(item.column.name)], None, {})
            for item in blueprint.columns
            if item.indexed
        )
        for name, columns, using, operators in indexes:
            selected = name or f"{blueprint.name}_{'_'.join(columns)}_index"
            self._operations.create_index(
                selected,
                blueprint.name,
                list(columns),
                postgresql_using=using or "btree",
                postgresql_ops=dict(operators),
            )

    def drop_if_exists(self, name: str) -> None:
        """Drop a table through the native IF EXISTS operation.

        Args:
            name: Trusted table identifier.
        """
        self._operations.drop_table(name, if_exists=True)


__all__ = ["Builder"]
