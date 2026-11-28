"""Build database schemas through Alembic and SQLAlchemy public APIs.

Schema builders participate in the application's current Unit of Work and
use SQLAlchemy inspection for metadata queries.
"""

from __future__ import annotations

import re
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal, TypedDict, Unpack

from alembic.migration import MigrationContext
from alembic.operations import BatchOperations, Operations
from sqlalchemy import (
    CHAR,
    JSON,
    BigInteger,
    Boolean,
    Column,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    LargeBinary,
    MetaData,
    Numeric,
    SmallInteger,
    String,
    Text,
    Time,
    UniqueConstraint,
    Uuid,
    inspect,
    literal,
    text,
)
from sqlalchemy.exc import ArgumentError, CompileError

from titanspan.contracts.database import DatabaseService
from titanspan.database.exceptions import DatabaseSchemaError
from titanspan.facades.base import Facade

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Sequence

    from sqlalchemy.engine import Connection as SQLConnection
    from sqlalchemy.engine.reflection import Inspector
    from sqlalchemy.sql.elements import TextClause
    from sqlalchemy.sql.schema import SchemaItem
    from sqlalchemy.sql.type_api import TypeEngine


@dataclass(frozen=True, slots=True)
class SchemaColumn:
    """Describe a reflected column without exposing backend objects.

    Attributes:
        name: Column identifier returned by the database Inspector.
        type_name: Human-readable SQLAlchemy type description.
        nullable: Whether the database permits a null value.
        primary_key: Whether the column participates in the primary key.
    """

    name: str
    type_name: str
    nullable: bool
    primary_key: bool


@dataclass(frozen=True, slots=True)
class SchemaIndex:
    """Describe one reflected database index.

    Attributes:
        name: Database index name, when provided by the dialect.
        columns: Indexed column names in declaration order.
        unique: Whether the index enforces uniqueness.
    """

    name: str | None
    columns: tuple[str, ...]
    unique: bool


@dataclass(frozen=True, slots=True)
class SchemaForeignKey:
    """Describe one reflected foreign-key constraint.

    Attributes:
        name: Constraint name, when provided by the dialect.
        columns: Constrained columns in declaration order.
        referred_table: Referenced table name.
        referred_columns: Referenced column names in declaration order.
    """

    name: str | None
    columns: tuple[str, ...]
    referred_table: str
    referred_columns: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class TableDescription:
    """Summarize reflected table structure for inspection tools.

    Attributes:
        name: Table identifier returned by the Inspector.
        schema: Selected database schema, when supplied.
        columns: Reflected column definitions.
        indexes: Reflected index definitions.
        foreign_keys: Reflected foreign-key constraints.
    """

    name: str
    schema: str | None
    columns: tuple[SchemaColumn, ...]
    indexes: tuple[SchemaIndex, ...]
    foreign_keys: tuple[SchemaForeignKey, ...]


class _Alteration(TypedDict):
    """Keep Alembic alteration arguments statically checked.

    The shape mirrors supported operation keyword arguments.
    """

    name: str
    existing_type: TypeEngine[Any]
    type_: TypeEngine[Any] | None
    nullable: bool | None
    server_default: str | TextClause | None
    comment: str | None | Literal[False]
    existing_comment: str | None


class _ColumnCommentOptions(TypedDict, total=False):
    """Type the optional comment settings accepted by column alterations.
    """  # fmt: skip

    comment: str | None
    existing_comment: str | None


_COLUMN_COMMENT_OPTIONS = frozenset(("comment", "existing_comment"))


_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_$]*$")
_SCHEMA_PARTS = 2
_DEFAULT_INDEX_PREFIX = "ix"
_TABLE_DESCRIPTION_NOT_FOUND = "The selected database table does not exist."
_TABLE_COMMENT_UNSUPPORTED = (
    "The selected database dialect does not support table comments."
)
_COLUMN_COMMENT_UNSUPPORTED = (
    "The selected database dialect does not support column comments."
)
_MIGRATION_OPERATIONS: ContextVar[Operations | None] = ContextVar(
    "titanspan_database_migration_operations",
    default=None,
)

type _Operation = Literal[
    "create",
    "create_if_missing",
    "alter",
    "drop",
    "drop_if_exists",
    "rename",
]


class Schema(Facade[DatabaseService]):
    """Expose schema definition and inspection through the active app.
    """  # fmt: skip

    service_contract = DatabaseService

    @classmethod
    def create(
        cls,
        table_name: str,
        *,
        connection: str | None = None,
    ) -> Blueprint:
        """Build a new table with typed column helpers.

        Args:
            table_name: Safe table name, optionally schema-qualified.
            connection: Optional named application connection.

        Returns:
            A context manager that applies DDL after successful declaration.
        """
        return Blueprint(
            cls.resolve_service(),
            table_name,
            "create",
            connection,
        )

    @classmethod
    def create_if_missing(
        cls,
        table_name: str,
        *,
        connection: str | None = None,
    ) -> Blueprint:
        """Create a table only when SQLAlchemy inspection finds no table.

        Args:
            table_name: Safe table name, optionally schema-qualified.
            connection: Optional named application connection.

        Returns:
            A context manager that conditionally creates the table.
        """
        return Blueprint(
            cls.resolve_service(),
            table_name,
            "create_if_missing",
            connection,
        )

    @classmethod
    def alter(
        cls,
        table_name: str,
        *,
        connection: str | None = None,
    ) -> Blueprint:
        """Collect supported table alteration operations.

        Args:
            table_name: Existing safe table name.
            connection: Optional named application connection.

        Returns:
            A context manager that applies declared alterations.
        """
        return Blueprint(
            cls.resolve_service(),
            table_name,
            "alter",
            connection,
        )

    @classmethod
    def drop(
        cls,
        table_name: str,
        *,
        connection: str | None = None,
    ) -> Blueprint:
        """Drop a table and fail when the selected table is missing.

        Args:
            table_name: Existing safe table name.
            connection: Optional named application connection.

        Returns:
            A context manager that drops the table.
        """
        return Blueprint(
            cls.resolve_service(),
            table_name,
            "drop",
            connection,
        )

    @classmethod
    def drop_if_exists(
        cls,
        table_name: str,
        *,
        connection: str | None = None,
    ) -> Blueprint:
        """Drop a table only when it exists on the selected connection.

        Args:
            table_name: Safe table name.
            connection: Optional named application connection.

        Returns:
            A context manager that conditionally drops the table.
        """
        return Blueprint(
            cls.resolve_service(),
            table_name,
            "drop_if_exists",
            connection,
        )

    @classmethod
    def drop_all(cls, *, connection: str | None = None) -> None:
        """Drop every table in the selected connection's default schema.

        Args:
            connection: Optional named application connection.
        """
        service = cls.resolve_service()
        with service.session(connection) as session:
            _drop_all_tables(session.connection())

    @classmethod
    async def drop_all_async(
        cls,
        *,
        connection: str | None = None,
    ) -> None:
        """Asynchronously drop tables using SQLAlchemy metadata ordering.

        Args:
            connection: Optional named application connection.
        """
        service = cls.resolve_service()
        async with service.session_async(connection) as session:
            async_connection = await session.connection()
            await async_connection.run_sync(_drop_all_tables)

    @classmethod
    def rename(
        cls,
        old_name: str,
        new_name: str,
        *,
        connection: str | None = None,
    ) -> Blueprint:
        """Rename one table using Alembic's dialect-aware operation.

        Args:
            old_name: Existing safe table name.
            new_name: Safe replacement table name.
            connection: Optional named application connection.

        Returns:
            A context manager that renames the table.
        """
        return Blueprint(
            cls.resolve_service(),
            old_name,
            "rename",
            connection,
            new_name=new_name,
        )

    @classmethod
    def has_table(
        cls,
        table_name: str,
        *,
        connection: str | None = None,
    ) -> bool:
        """Check for a table through SQLAlchemy's public Inspector.

        Args:
            table_name: Safe table name, optionally schema-qualified.
            connection: Optional named application connection.

        Returns:
            Whether the selected database contains the table.
        """
        return _inspect_sync(
            cls.resolve_service(),
            connection,
            lambda inspector, schema, name: inspector.has_table(
                name,
                schema=schema,
            ),
            table_name,
        )

    @classmethod
    async def has_table_async(
        cls,
        table_name: str,
        *,
        connection: str | None = None,
    ) -> bool:
        """Asynchronously inspect whether a table exists.

        Args:
            table_name: Safe table name, optionally schema-qualified.
            connection: Optional named application connection.

        Returns:
            Whether the selected database contains the table.
        """
        return await _inspect_async(
            cls.resolve_service(),
            connection,
            lambda inspector, schema, name: inspector.has_table(
                name,
                schema=schema,
            ),
            table_name,
        )

    @classmethod
    def has_column(
        cls,
        table_name: str,
        column_name: str,
        *,
        connection: str | None = None,
    ) -> bool:
        """Check for a column through SQLAlchemy table reflection.

        Args:
            table_name: Safe table name, optionally schema-qualified.
            column_name: Safe column identifier.
            connection: Optional named application connection.

        Returns:
            Whether the table contains the selected column.
        """
        _validate_identifier(column_name)
        return _inspect_sync(
            cls.resolve_service(),
            connection,
            lambda inspector, schema, name: column_name
            in {
                item["name"]
                for item in inspector.get_columns(name, schema=schema)
            },
            table_name,
        )

    @classmethod
    async def has_column_async(
        cls,
        table_name: str,
        column_name: str,
        *,
        connection: str | None = None,
    ) -> bool:
        """Asynchronously inspect whether a table contains a column.

        Args:
            table_name: Safe table name, optionally schema-qualified.
            column_name: Safe column identifier.
            connection: Optional named application connection.

        Returns:
            Whether the table contains the selected column.
        """
        _validate_identifier(column_name)
        return await _inspect_async(
            cls.resolve_service(),
            connection,
            lambda inspector, schema, name: column_name
            in {
                item["name"]
                for item in inspector.get_columns(name, schema=schema)
            },
            table_name,
        )

    @classmethod
    def has_columns(
        cls,
        table_name: str,
        column_names: Sequence[str],
        *,
        connection: str | None = None,
    ) -> bool:
        """Check that every requested column exists in a table.

        Args:
            table_name: Safe table name, optionally schema-qualified.
            column_names: Safe column identifiers to check.
            connection: Optional named application connection.

        Returns:
            Whether the table contains every requested column.
        """
        for column_name in column_names:
            _validate_identifier(column_name)
        expected = frozenset(column_names)
        return _inspect_sync(
            cls.resolve_service(),
            connection,
            lambda inspector, schema, name: expected.issubset(
                item["name"]
                for item in inspector.get_columns(name, schema=schema)
            ),
            table_name,
        )

    @classmethod
    async def has_columns_async(
        cls,
        table_name: str,
        column_names: Sequence[str],
        *,
        connection: str | None = None,
    ) -> bool:
        """Asynchronously check that all requested columns exist.

        Args:
            table_name: Safe table name, optionally schema-qualified.
            column_names: Safe column identifiers to check.
            connection: Optional named application connection.

        Returns:
            Whether the table contains every requested column.
        """
        for column_name in column_names:
            _validate_identifier(column_name)
        expected = frozenset(column_names)
        return await _inspect_async(
            cls.resolve_service(),
            connection,
            lambda inspector, schema, name: expected.issubset(
                item["name"]
                for item in inspector.get_columns(name, schema=schema)
            ),
            table_name,
        )

    @classmethod
    def has_index(
        cls,
        table_name: str,
        index_name: str,
        *,
        connection: str | None = None,
    ) -> bool:
        """Check whether a table has the named SQLAlchemy reflected index.

        Args:
            table_name: Safe table name, optionally schema-qualified.
            index_name: Safe index identifier.
            connection: Optional named application connection.

        Returns:
            Whether the named index is present.
        """
        _validate_identifier(index_name)
        return _inspect_sync(
            cls.resolve_service(),
            connection,
            lambda inspector, schema, name: any(
                index["name"] == index_name
                for index in inspector.get_indexes(name, schema=schema)
            ),
            table_name,
        )

    @classmethod
    async def has_index_async(
        cls,
        table_name: str,
        index_name: str,
        *,
        connection: str | None = None,
    ) -> bool:
        """Asynchronously check whether an index exists on one table.

        Args:
            table_name: Safe table name, optionally schema-qualified.
            index_name: Safe index identifier.
            connection: Optional named application connection.

        Returns:
            Whether the named index is present.
        """
        _validate_identifier(index_name)
        return await _inspect_async(
            cls.resolve_service(),
            connection,
            lambda inspector, schema, name: any(
                index["name"] == index_name
                for index in inspector.get_indexes(name, schema=schema)
            ),
            table_name,
        )

    @classmethod
    def has_foreign_key(
        cls,
        table_name: str,
        column_name: str,
        referred_table: str,
        *,
        connection: str | None = None,
    ) -> bool:
        """Check for a foreign key from one column to a target table.

        Args:
            table_name: Safe local table name.
            column_name: Safe local column name.
            referred_table: Safe referenced table name.
            connection: Optional named application connection.

        Returns:
            Whether the Inspector reports the requested relationship.
        """
        _validate_identifier(column_name)
        target_schema, target_name = _split_table_name(referred_table)
        return _inspect_sync(
            cls.resolve_service(),
            connection,
            lambda inspector, schema, name: any(
                column_name in (foreign_key["constrained_columns"] or ())
                and foreign_key["referred_table"] == target_name
                and foreign_key["referred_schema"] == target_schema
                for foreign_key in inspector.get_foreign_keys(
                    name,
                    schema=schema,
                )
            ),
            table_name,
        )

    @classmethod
    async def has_foreign_key_async(
        cls,
        table_name: str,
        column_name: str,
        referred_table: str,
        *,
        connection: str | None = None,
    ) -> bool:
        """Asynchronously inspect a local foreign-key declaration.

        Args:
            table_name: Safe local table name.
            column_name: Safe local column name.
            referred_table: Safe referenced table name.
            connection: Optional named application connection.

        Returns:
            Whether the Inspector reports the requested relationship.
        """
        _validate_identifier(column_name)
        target_schema, target_name = _split_table_name(referred_table)
        return await _inspect_async(
            cls.resolve_service(),
            connection,
            lambda inspector, schema, name: any(
                column_name in (foreign_key["constrained_columns"] or ())
                and foreign_key["referred_table"] == target_name
                and foreign_key["referred_schema"] == target_schema
                for foreign_key in inspector.get_foreign_keys(
                    name,
                    schema=schema,
                )
            ),
            table_name,
        )

    @classmethod
    def list_columns(
        cls,
        table_name: str,
        *,
        connection: str | None = None,
    ) -> list[str]:
        """Return reflected column names in database declaration order.

        Args:
            table_name: Safe table name, optionally schema-qualified.
            connection: Optional named application connection.

        Returns:
            Column names returned by the selected dialect's Inspector.
        """
        return _inspect_sync(
            cls.resolve_service(),
            connection,
            lambda inspector, schema, name: [
                column["name"]
                for column in inspector.get_columns(name, schema=schema)
            ],
            table_name,
        )

    @classmethod
    async def list_columns_async(
        cls,
        table_name: str,
        *,
        connection: str | None = None,
    ) -> list[str]:
        """Asynchronously return reflected column names in declaration order.

        Args:
            table_name: Safe table name, optionally schema-qualified.
            connection: Optional named application connection.

        Returns:
            Column names returned by the selected dialect's Inspector.
        """
        return await _inspect_async(
            cls.resolve_service(),
            connection,
            lambda inspector, schema, name: [
                column["name"]
                for column in inspector.get_columns(name, schema=schema)
            ],
            table_name,
        )

    @classmethod
    def list_tables(
        cls,
        *,
        schema: str | None = None,
        connection: str | None = None,
    ) -> list[str]:
        """List table names through SQLAlchemy reflection.

        Args:
            schema: Optional safe database schema.
            connection: Optional named application connection.

        Returns:
            Names returned by the selected dialect's Inspector.
        """
        _validate_optional_identifier(schema)
        return _inspect_list_sync(
            cls.resolve_service(),
            connection,
            schema,
        )

    @classmethod
    async def list_tables_async(
        cls,
        *,
        schema: str | None = None,
        connection: str | None = None,
    ) -> list[str]:
        """Asynchronously list table names through SQLAlchemy reflection.

        Args:
            schema: Optional safe database schema.
            connection: Optional named application connection.

        Returns:
            Names returned by the selected dialect's Inspector.
        """
        _validate_optional_identifier(schema)
        return await _inspect_list_async(
            cls.resolve_service(),
            connection,
            schema,
        )

    @classmethod
    def list_views(
        cls,
        *,
        schema: str | None = None,
        connection: str | None = None,
    ) -> list[str]:
        """List database views through SQLAlchemy reflection.

        Args:
            schema: Optional safe database schema.
            connection: Optional named application connection.

        Returns:
            View names returned by the selected dialect's Inspector.
        """
        _validate_optional_identifier(schema)
        return _inspect_list_sync(
            cls.resolve_service(),
            connection,
            schema,
            views=True,
        )

    @classmethod
    async def list_views_async(
        cls,
        *,
        schema: str | None = None,
        connection: str | None = None,
    ) -> list[str]:
        """Asynchronously list database views through reflection.

        Args:
            schema: Optional safe database schema.
            connection: Optional named application connection.

        Returns:
            View names returned by the selected dialect's Inspector.
        """
        _validate_optional_identifier(schema)
        return await _inspect_list_async(
            cls.resolve_service(),
            connection,
            schema,
            views=True,
        )

    @classmethod
    def describe_table(
        cls,
        table_name: str,
        *,
        connection: str | None = None,
    ) -> TableDescription:
        """Return reflected columns, indexes, and foreign keys.

        Args:
            table_name: Safe table name, optionally schema-qualified.
            connection: Optional named application connection.

        Returns:
            A typed description built from SQLAlchemy Inspector metadata.

        Raises:
            DatabaseSchemaError: If the table is absent or metadata is invalid.
        """
        return _inspect_sync(
            cls.resolve_service(),
            connection,
            _describe_table,
            table_name,
        )

    @classmethod
    async def describe_table_async(
        cls,
        table_name: str,
        *,
        connection: str | None = None,
    ) -> TableDescription:
        """Asynchronously describe reflected table metadata.

        Args:
            table_name: Safe table name, optionally schema-qualified.
            connection: Optional named application connection.

        Returns:
            A typed description built through SQLAlchemy's async bridge.

        Raises:
            DatabaseSchemaError: If the table is absent or metadata is invalid.
        """
        return await _inspect_async(
            cls.resolve_service(),
            connection,
            _describe_table,
            table_name,
        )


class Blueprint:
    """Collect a table definition and execute it as one Alembic operation.
    """  # fmt: skip

    def __init__(
        self,
        service: DatabaseService,
        table_name: str,
        operation: _Operation,
        connection: str | None,
        *,
        new_name: str | None = None,
    ) -> None:
        """Create a builder bound to one app service and logical connection.

        Args:
            service: Canonical application Database service.
            table_name: Safe selected table name.
            operation: Schema operation applied after declarations complete.
            connection: Optional named connection for this operation.
            new_name: Safe target table name for a rename operation.

        Raises:
            DatabaseSchemaError: If identifiers are unsafe.
        """
        self._service = service
        self._schema, self._table_name = _split_table_name(table_name)
        self._operation = operation
        self._connection = connection
        self._new_name = new_name
        if new_name is not None:
            _split_table_name(new_name)
        self._columns: list[ColumnDefinition] = []
        self._constraints: list[SchemaItem] = []
        self._indexes: list[tuple[str | None, tuple[str, ...], bool]] = []
        self._drop_columns: list[str] = []
        self._drop_indexes: list[str] = []
        self._drop_constraints: list[tuple[str, str]] = []
        self._rename_columns: list[tuple[str, str]] = []
        self._alterations: list[_Alteration] = []
        self._table_comment: str | None = None
        self._drop_table_comment = False

    def comment(self, value: str) -> Blueprint:
        """Set a table comment during creation or alteration.

        Args:
            value: Comment text authored by the application developer.

        Returns:
            This blueprint.

        Raises:
            DatabaseSchemaError: If this operation cannot set a comment.
        """
        if self._operation not in (
            "create",
            "create_if_missing",
            "alter",
        ):
            message = (
                "Table comments can only be set when creating or altering."
            )
            raise DatabaseSchemaError(message)
        self._table_comment = value
        self._drop_table_comment = False
        return self

    def drop_comment(self) -> Blueprint:
        """Remove a table comment while altering the table.

        Returns:
            This blueprint.

        Raises:
            DatabaseSchemaError: If comments cannot be removed by this
                operation.
        """
        if self._operation != "alter":
            message = "Table comments can only be removed while altering."
            raise DatabaseSchemaError(message)
        self._table_comment = None
        self._drop_table_comment = True
        return self

    def __enter__(self) -> Blueprint:
        """Return the builder for synchronous schema declarations.

        Returns:
            This blueprint.
        """
        return self

    def __exit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        traceback: object | None,
    ) -> bool:
        """Apply DDL only after a successful synchronous declaration.

        Args:
            exception_type: Exception type raised by the declaration body.
            exception: Exception raised by the declaration body.
            traceback: Traceback supplied by the context manager protocol.

        Returns:
            ``False`` so declaration exceptions continue to propagate.
        """
        if exception_type is None:
            self.apply()
        return False

    async def __aenter__(self) -> Blueprint:
        """Return the builder for asynchronous schema declarations.

        Returns:
            This blueprint.
        """
        return self

    async def __aexit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        traceback: object | None,
    ) -> bool:
        """Apply DDL asynchronously after successful declarations.

        Args:
            exception_type: Exception type raised by the declaration body.
            exception: Exception raised by the declaration body.
            traceback: Traceback supplied by the context manager protocol.

        Returns:
            ``False`` so declaration exceptions continue to propagate.
        """
        if exception_type is None:
            await self.apply_async()
        return False

    def id(self, name: str = "id") -> ColumnDefinition:
        """Add a generated integer primary key column.

        Args:
            name: Primary key column name.

        Returns:
            The column definition for additional modifiers.
        """
        return self._add_column(
            name,
            Integer(),
            primary_key=True,
            autoincrement=True,
        )

    def integer(self, name: str) -> ColumnDefinition:
        """Add an integer column.

        Args:
            name: Safe column name.

        Returns:
            The column definition for additional modifiers.
        """
        return self._add_column(name, Integer())

    def big_integer(self, name: str) -> ColumnDefinition:
        """Add a large integer column.

        Args:
            name: Safe column name.

        Returns:
            The column definition for additional modifiers.
        """
        return self._add_column(name, BigInteger())

    def small_integer(self, name: str) -> ColumnDefinition:
        """Add a small integer column.

        Args:
            name: Safe column name.

        Returns:
            The column definition for additional modifiers.
        """
        return self._add_column(name, SmallInteger())

    def foreign_id(self, name: str) -> ColumnDefinition:
        """Add an integer column intended to reference another model key.

        Args:
            name: Safe foreign key column name.

        Returns:
            The column definition, including ``references`` configuration.
        """
        return self._add_column(name, Integer())

    def foreign_uuid(self, name: str) -> ColumnDefinition:
        """Add a UUID column for a UUID-backed foreign key.

        Args:
            name: Safe foreign-key column name.

        Returns:
            The column definition for a following ``references`` call.
        """
        return self._add_column(name, Uuid(as_uuid=True))

    def foreign_ulid(self, name: str) -> ColumnDefinition:
        """Add a 26-character column for a ULID-backed foreign key.

        Args:
            name: Safe foreign-key column name.

        Returns:
            The column definition for a following ``references`` call.
        """
        return self._add_column(name, String(26))

    def ulid(self, name: str) -> ColumnDefinition:
        """Add a string column sized for a canonical ULID value.

        Args:
            name: Safe column name.

        Returns:
            The column definition for additional modifiers.
        """
        return self._add_column(name, String(26))

    def char(self, name: str, *, length: int = 1) -> ColumnDefinition:
        """Add a fixed-width character column.

        Args:
            name: Safe column name.
            length: Positive fixed character width.

        Returns:
            The column definition for additional modifiers.
        """
        if length <= 0:
            message = "Character length must be positive."
            raise DatabaseSchemaError(message)
        return self._add_column(name, CHAR(length))

    def morphs(
        self,
        name: str,
        *,
        nullable: bool = False,
    ) -> Blueprint:
        """Add a trusted type discriminator and integer morph key pair.

        Args:
            name: Safe relationship name used for the generated columns.
            nullable: Whether both discriminator and key permit NULL.

        Returns:
            This blueprint for further declarations.
        """
        _validate_identifier(name)
        discriminator = self.string(f"{name}_type")
        identifier = self.big_integer(f"{name}_id")
        if nullable:
            discriminator.nullable()
            identifier.nullable()
        return self

    def nullable_morphs(self, name: str) -> Blueprint:
        """Add nullable type and key columns for a morph association.

        Args:
            name: Safe relationship name used for the generated columns.

        Returns:
            This blueprint for further declarations.
        """
        return self.morphs(name, nullable=True)

    def boolean(self, name: str) -> ColumnDefinition:
        """Add a boolean column.

        Args:
            name: Safe column name.

        Returns:
            The column definition for additional modifiers.
        """
        return self._add_column(name, Boolean())

    def string(
        self,
        name: str,
        *,
        length: int = 255,
    ) -> ColumnDefinition:
        """Add a bounded text column.

        Args:
            name: Safe column name.
            length: Maximum character length required by the dialect.

        Returns:
            The column definition for additional modifiers.
        """
        if length <= 0:
            message = "String length must be positive."
            raise DatabaseSchemaError(message)
        return self._add_column(name, String(length))

    def text(self, name: str) -> ColumnDefinition:
        """Add an unbounded text column.

        Args:
            name: Safe column name.

        Returns:
            The column definition for additional modifiers.
        """
        return self._add_column(name, Text())

    def binary(self, name: str) -> ColumnDefinition:
        """Add a binary large-object column.

        Args:
            name: Safe column name.

        Returns:
            The column definition for additional modifiers.
        """
        return self._add_column(name, LargeBinary())

    def decimal(
        self,
        name: str,
        *,
        precision: int = 10,
        scale: int = 2,
    ) -> ColumnDefinition:
        """Add a fixed-precision decimal column.

        Args:
            name: Safe column name.
            precision: Total significant decimal digits.
            scale: Digits stored after the decimal point.

        Returns:
            The column definition for additional modifiers.
        """
        if precision <= 0 or scale < 0 or scale > precision:
            message = "Invalid decimal precision or scale."
            raise DatabaseSchemaError(message)
        return self._add_column(name, Numeric(precision, scale))

    def float(self, name: str) -> ColumnDefinition:
        """Add a floating-point column.

        Args:
            name: Safe column name.

        Returns:
            The column definition for additional modifiers.
        """
        return self._add_column(name, Float())

    def date(self, name: str) -> ColumnDefinition:
        """Add a date column.

        Args:
            name: Safe column name.

        Returns:
            The column definition for additional modifiers.
        """
        return self._add_column(name, Date())

    def time(self, name: str) -> ColumnDefinition:
        """Add a time column.

        Args:
            name: Safe column name.

        Returns:
            The column definition for additional modifiers.
        """
        return self._add_column(name, Time(timezone=True))

    def datetime(self, name: str) -> ColumnDefinition:
        """Add a timezone-aware datetime column where the dialect supports it.

        Args:
            name: Safe column name.

        Returns:
            The column definition for additional modifiers.
        """
        return self._add_column(name, DateTime(timezone=True))

    def timestamp(self, name: str) -> ColumnDefinition:
        """Add a timezone-aware timestamp column where supported.

        Args:
            name: Safe column name.

        Returns:
            The column definition for additional modifiers.
        """
        return self._add_column(name, DateTime(timezone=True))

    def uuid(self, name: str) -> ColumnDefinition:
        """Add a native UUID column where supported by the dialect.

        Args:
            name: Safe column name.

        Returns:
            The column definition for additional modifiers.
        """
        return self._add_column(name, Uuid(as_uuid=True))

    def json(self, name: str) -> ColumnDefinition:
        """Add a JSON column through SQLAlchemy's portable type.

        Args:
            name: Safe column name.

        Returns:
            The column definition for additional modifiers.
        """
        return self._add_column(name, JSON())

    def enum(self, name: str, *values: str) -> ColumnDefinition:
        """Add an enumerated string column.

        Args:
            name: Safe column name.
            values: Trusted allowed string values.

        Returns:
            The column definition for additional modifiers.
        """
        if not values or len(set(values)) != len(values):
            message = "Enum values must be unique and nonempty."
            raise DatabaseSchemaError(message)
        return self._add_column(name, Enum(*values, name=f"{name}_enum"))

    def timestamps(self) -> Blueprint:
        """Add nullable timezone-aware creation and update timestamps.

        Returns:
            This blueprint for further declarations.
        """
        self.datetime("created_at").nullable()
        self.datetime("updated_at").nullable()
        return self

    def soft_deletes(self, name: str = "deleted_at") -> ColumnDefinition:
        """Add a nullable timestamp used by soft-delete model behavior.

        Args:
            name: Safe deletion timestamp column name.

        Returns:
            The column definition for additional modifiers.
        """
        return self.datetime(name).nullable()

    def unique(
        self,
        *column_names: str,
        name: str | None = None,
    ) -> Blueprint:
        """Add a table-level unique constraint.

        Args:
            column_names: One or more safe column identifiers.
            name: Optional explicit constraint name.

        Returns:
            This blueprint for further declarations.
        """
        _validate_columns(column_names)
        _validate_optional_identifier(name)
        self._constraints.append(UniqueConstraint(*column_names, name=name))
        return self

    def index(
        self,
        *column_names: str,
        name: str | None = None,
        unique: bool = False,
    ) -> Blueprint:
        """Add a single or composite index after creating the table.

        Args:
            column_names: One or more safe column identifiers.
            name: Optional explicit index name.
            unique: Whether the database must enforce unique values.

        Returns:
            This blueprint for further declarations.
        """
        _validate_columns(column_names)
        _validate_optional_identifier(name)
        self._indexes.append((name, tuple(column_names), unique))
        return self

    def foreign(
        self,
        *column_names: str,
        references: str,
        referenced_columns: Sequence[str] = ("id",),
        name: str | None = None,
        on_delete: str | None = None,
        on_update: str | None = None,
    ) -> Blueprint:
        """Add a table-level foreign key with validated identifiers.

        Args:
            column_names: Local columns participating in the constraint.
            references: Safe target table, optionally schema-qualified.
            referenced_columns: Corresponding target columns.
            name: Optional explicit constraint name.
            on_delete: Optional supported database delete action.
            on_update: Optional supported database update action.

        Returns:
            This blueprint for further declarations.
        """
        self._require_operation("create")
        _validate_columns(column_names)
        _validate_columns(referenced_columns)
        _validate_optional_identifier(name)
        if len(column_names) != len(referenced_columns):
            message = "Foreign-key column counts must match."
            raise DatabaseSchemaError(message)
        schema, table_name = _split_table_name(references)
        target = [
            f"{schema}.{table_name}.{column}"
            if schema is not None
            else f"{table_name}.{column}"
            for column in referenced_columns
        ]
        self._constraints.append(
            ForeignKeyConstraint(
                column_names,
                target,
                name=name,
                ondelete=_validate_action(on_delete),
                onupdate=_validate_action(on_update),
            ),
        )
        return self

    def drop_index(self, name: str) -> Blueprint:
        """Drop a named index from an existing table.

        Args:
            name: Safe index identifier.

        Returns:
            This blueprint for further declarations.
        """
        self._require_operation("alter")
        _validate_identifier(name)
        self._drop_indexes.append(name)
        return self

    def drop_constraint(
        self,
        name: str,
        *,
        type_: Literal["foreignkey", "unique", "check", "primary"],
    ) -> Blueprint:
        """Drop a named supported constraint through Alembic.

        Args:
            name: Safe database constraint identifier.
            type_: Alembic constraint category for the selected dialect.

        Returns:
            This blueprint for further declarations.
        """
        self._require_operation("alter")
        _validate_identifier(name)
        self._drop_constraints.append((name, type_))
        return self

    def drop_column(self, name: str) -> Blueprint:
        """Drop a column from an altered table.

        Args:
            name: Existing safe column identifier.

        Returns:
            This blueprint for further declarations.
        """
        self._require_operation("alter")
        _validate_identifier(name)
        self._drop_columns.append(name)
        return self

    def rename_column(self, old_name: str, new_name: str) -> Blueprint:
        """Rename one column through Alembic's dialect-aware operation.

        Args:
            old_name: Existing safe column name.
            new_name: Safe replacement column name.

        Returns:
            This blueprint for further declarations.
        """
        self._require_operation("alter")
        _validate_columns((old_name, new_name))
        self._rename_columns.append((old_name, new_name))
        return self

    def alter_column(
        self,
        name: str,
        *,
        existing_type: TypeEngine[Any],
        type_: TypeEngine[Any] | None = None,
        nullable: bool | None = None,
        server_default: str | TextClause | None = None,
        **options: Unpack[_ColumnCommentOptions],
    ) -> Blueprint:
        """Alter a column using Alembic's dialect-specific implementation.

        Args:
            name: Safe column name.
            existing_type: Current SQLAlchemy type for dialect correctness.
            type_: Optional replacement SQLAlchemy type.
            nullable: Optional replacement nullability.
            server_default: Trusted SQL default expression or ``None``.
            options: Optional column comment update. Set ``comment`` to text,
                or ``None`` to remove it. Supply ``existing_comment`` when a
                dialect needs the old value while changing other attributes.

        Returns:
            This blueprint for further declarations.
        """
        self._require_operation("alter")
        _validate_identifier(name)
        unexpected_options = options.keys() - _COLUMN_COMMENT_OPTIONS
        if unexpected_options:
            message = "Unsupported column alteration option."
            raise DatabaseSchemaError(message)
        self._alterations.append(
            _Alteration(
                name=name,
                existing_type=existing_type,
                type_=type_,
                nullable=nullable,
                server_default=server_default,
                comment=options.get("comment", False),
                existing_comment=options.get("existing_comment"),
            ),
        )
        return self

    def apply(self) -> None:
        """Apply the declared operation synchronously in the app Unit of Work.
        """  # fmt: skip
        operations = _MIGRATION_OPERATIONS.get()
        if operations is not None:
            self._apply(operations)
            return
        with self._service.session(self._connection) as session:
            connection = session.connection()
            self._apply(Operations(MigrationContext.configure(connection)))

    async def apply_async(self) -> None:
        """Apply the declared operation through the async app Unit of Work.
        """  # fmt: skip
        operations = _MIGRATION_OPERATIONS.get()
        if operations is not None:
            self._apply(operations)
            return
        async with self._service.session_async(
            self._connection,
        ) as session:
            connection = await session.connection()
            await connection.run_sync(
                lambda sync_connection: self._apply(
                    Operations(MigrationContext.configure(sync_connection)),
                ),
            )

    def _apply(self, operations: Operations) -> None:
        """Apply collected DDL through Alembic's public Operations API.

        Args:
            operations: Alembic operations bound to the owned SQL connection.
        """
        if self._operation in ("create", "create_if_missing"):
            self._apply_create(operations)
        elif self._operation == "alter":
            self._apply_alter(operations)
        elif self._operation in ("drop", "drop_if_exists"):
            self._apply_drop(operations)
        else:
            self._apply_rename(operations)

    def _apply_create(self, operations: Operations) -> None:
        """Create this table and its declared indexes.

        Args:
            operations: Alembic operations bound to the owned SQL connection.
        """
        exists = _table_exists(
            operations.get_bind(),
            self._schema,
            self._table_name,
        )
        if self._operation == "create_if_missing" and exists:
            return
        columns = [definition.build() for definition in self._columns]
        operations.create_table(
            self._table_name,
            *columns,
            *self._constraints,
            schema=self._schema,
        )
        for name, column_names, unique in self._indexes:
            index_name = name or _index_name(self._table_name, column_names)
            operations.create_index(
                index_name,
                self._table_name,
                list(column_names),
                unique=unique,
                schema=self._schema,
            )
        self._apply_table_comment(operations)

    def _apply_alter(self, operations: Operations) -> None:
        """Apply declared column and index changes to an existing table.

        Args:
            operations: Alembic operations bound to the owned SQL connection.
        """
        # Alembic batch mode rebuilds SQLite tables only when the dialect
        # cannot express a requested alteration with native DDL.
        with operations.batch_alter_table(
            self._table_name,
            schema=self._schema,
        ) as batch:
            self._apply_alter_batch(batch)
        for name, column_names, unique in self._indexes:
            index_name = name or _index_name(self._table_name, column_names)
            operations.create_index(
                index_name,
                self._table_name,
                list(column_names),
                unique=unique,
                schema=self._schema,
            )
        self._apply_table_comment(operations)

    def _apply_alter_batch(self, operations: BatchOperations) -> None:
        """Apply table-bound changes through Alembic's batch API.

        Args:
            operations: Batch operations bound to the selected table.
        """
        for index_name in self._drop_indexes:
            operations.drop_index(index_name)
        for constraint_name, constraint_type in self._drop_constraints:
            operations.drop_constraint(
                constraint_name,
                type_=constraint_type,
            )
        for definition in self._columns:
            operations.add_column(definition.build())
        for old_name, new_name in self._rename_columns:
            operations.alter_column(
                old_name,
                new_column_name=new_name,
            )
        for alteration in self._alterations:
            if alteration["comment"] is not False:
                self._require_comment_support(
                    operations,
                    _COLUMN_COMMENT_UNSUPPORTED,
                )
            operations.alter_column(
                alteration["name"],
                existing_type=alteration["existing_type"],
                type_=alteration["type_"],
                nullable=alteration["nullable"],
                server_default=alteration["server_default"],
                comment=alteration["comment"],
                existing_comment=alteration["existing_comment"],
            )
        for column_name in self._drop_columns:
            operations.drop_column(column_name)

    def _apply_table_comment(self, operations: Operations) -> None:
        """Apply comment changes through Alembic's dialect-aware API.

        Args:
            operations: Alembic operations bound to the owned SQL connection.

        Raises:
            DatabaseSchemaError: If the dialect does not support comments.
        """
        if not (self._table_comment is not None or self._drop_table_comment):
            return
        self._require_comment_support(
            operations,
            _TABLE_COMMENT_UNSUPPORTED,
        )
        if self._table_comment is not None:
            operations.create_table_comment(
                self._table_name,
                self._table_comment,
                schema=self._schema,
            )
        elif self._drop_table_comment:
            operations.drop_table_comment(
                self._table_name,
                schema=self._schema,
            )

    @staticmethod
    def _require_comment_support(
        operations: Operations | BatchOperations,
        message: str,
    ) -> None:
        """Require the selected SQLAlchemy dialect to support comments.

        Args:
            operations: Table-bound Alembic operations on the owned connection.
            message: Typed schema error used when comments are unsupported.

        Raises:
            DatabaseSchemaError: If the dialect does not advertise comments.
        """
        if operations.get_bind().dialect.supports_comments is not True:
            raise DatabaseSchemaError(message)

    def _apply_drop(self, operations: Operations) -> None:
        """Drop the selected table, respecting conditional-drop semantics.

        Args:
            operations: Alembic operations bound to the owned SQL connection.
        """
        if self._operation == "drop_if_exists" and not _table_exists(
            operations.get_bind(),
            self._schema,
            self._table_name,
        ):
            return
        operations.drop_table(self._table_name, schema=self._schema)

    def _apply_rename(self, operations: Operations) -> None:
        """Rename the table without moving it between schemas.

        Args:
            operations: Alembic operations bound to the owned SQL connection.
        """
        if self._new_name is None:
            message = "A table rename requires a target name."
            raise DatabaseSchemaError(message)
        new_schema, target_name = _split_table_name(self._new_name)
        if self._schema != new_schema:
            message = "A table rename cannot move a table between schemas."
            raise DatabaseSchemaError(message)
        operations.rename_table(
            self._table_name,
            target_name,
            schema=self._schema,
        )

    def _add_column(
        self,
        name: str,
        type_: TypeEngine[Any],
        *,
        nullable: bool = False,
        primary_key: bool = False,
        autoincrement: bool = False,
    ) -> ColumnDefinition:
        """Append a typed column to this create or alter blueprint.

        Args:
            name: Safe new column name.
            type_: SQLAlchemy column type.
            nullable: Whether values may be SQL NULL.
            primary_key: Whether the column is a primary key.
            autoincrement: Whether the backend should generate integer keys.

        Returns:
            A mutable column declaration for fluent modifiers.
        """
        _validate_identifier(name)
        if self._operation not in ("create", "create_if_missing", "alter"):
            message = "The selected schema operation does not accept columns."
            raise DatabaseSchemaError(message)
        definition = ColumnDefinition(
            self,
            name,
            type_,
            nullable=nullable,
            primary_key=primary_key,
            autoincrement=autoincrement,
        )
        self._columns.append(definition)
        return definition

    def _require_operation(self, expected: _Operation) -> None:
        """Require the blueprint operation that owns a declaration.

        Args:
            expected: Required schema operation.

        Raises:
            DatabaseSchemaError: If the operation does not match.
        """
        if self._operation is not expected:
            message = f"This declaration requires a {expected} blueprint."
            raise DatabaseSchemaError(message)


@contextmanager
def use_migration_operations(
    operations: Operations,
) -> Generator[None, None, None]:
    """Bind Alembic operations while a native migration method runs.

    Args:
        operations: Alembic Operations bound to the migration connection.

    Yields:
        Control while Schema blueprints use the migration transaction.
    """
    token = _MIGRATION_OPERATIONS.set(operations)
    try:
        yield
    finally:
        _MIGRATION_OPERATIONS.reset(token)


class ColumnDefinition:
    """Collect safe SQLAlchemy column options before DDL is emitted.
    """  # fmt: skip

    def __init__(
        self,
        blueprint: Blueprint,
        name: str,
        type_: TypeEngine[Any],
        *,
        nullable: bool,
        primary_key: bool,
        autoincrement: bool,
    ) -> None:
        """Create a mutable definition owned by one blueprint.

        Args:
            blueprint: Builder that will apply the column.
            name: Safe column identifier.
            type_: SQLAlchemy database type.
            nullable: Initial SQL NULL policy.
            primary_key: Whether this is a primary key.
            autoincrement: Whether the database generates integer values.
        """
        self._blueprint = blueprint
        self._name = name
        self._type = type_
        self._nullable = nullable
        self._primary_key = primary_key
        self._autoincrement = autoincrement
        self._default: str | None = None
        self._server_default: str | TextClause | None = None
        self._unique = False
        self._index = False
        self._comment: str | None = None
        self._foreign_key: ForeignKey | None = None

    def nullable(self, enabled: bool = True) -> ColumnDefinition:
        """Set whether the column accepts SQL NULL values.

        Args:
            enabled: Whether null values are permitted.

        Returns:
            This column definition.
        """
        self._nullable = enabled
        return self

    def default(self, value: object) -> ColumnDefinition:
        """Set a portable server default from a safely compiled literal.

        Args:
            value: Scalar value supported by SQLAlchemy literal compilation.

        Returns:
            This column definition.

        Raises:
            DatabaseSchemaError: If SQLAlchemy cannot compile the value.
        """
        try:
            self._default = str(
                literal(value).compile(
                    compile_kwargs={"literal_binds": True},
                )
            )
        except (ArgumentError, CompileError, TypeError) as error:
            message = "The schema default must be a supported scalar value."
            raise DatabaseSchemaError(message) from error
        return self

    def server_default(
        self,
        expression: str | TextClause,
    ) -> ColumnDefinition:
        """Set an explicit trusted SQL server-default expression.

        Args:
            expression: Application-authored SQL expression.

        Returns:
            This column definition.
        """
        self._server_default = (
            text(expression) if isinstance(expression, str) else expression
        )
        return self

    def unique(self, enabled: bool = True) -> ColumnDefinition:
        """Add a column-level unique constraint.

        Args:
            enabled: Whether uniqueness is enforced by the database.

        Returns:
            This column definition.
        """
        self._unique = enabled
        return self

    def index(self, enabled: bool = True) -> ColumnDefinition:
        """Create a single-column database index.

        Args:
            enabled: Whether SQLAlchemy should create the index.

        Returns:
            This column definition.
        """
        self._index = enabled
        return self

    def comment(self, value: str) -> ColumnDefinition:
        """Set a database column comment where the dialect supports it.

        Args:
            value: Comment text authored by the application developer.

        Returns:
            This column definition.
        """
        self._comment = value
        return self

    def references(
        self,
        table_name: str,
        column_name: str = "id",
        *,
        on_delete: str | None = None,
        on_update: str | None = None,
    ) -> ColumnDefinition:
        """Add a foreign key to a safe table and column identifier.

        Args:
            table_name: Safe target table, optionally schema-qualified.
            column_name: Safe target column.
            on_delete: Optional supported database delete action.
            on_update: Optional supported database update action.

        Returns:
            This column definition.
        """
        schema, table = _split_table_name(table_name)
        _validate_identifier(column_name)
        target = f"{schema}.{table}" if schema is not None else table
        self._foreign_key = ForeignKey(
            f"{target}.{column_name}",
            ondelete=_validate_action(on_delete),
            onupdate=_validate_action(on_update),
        )
        return self

    def build(self) -> Column[Any]:
        """Construct a SQLAlchemy Column from the collected options.

        Returns:
            A column configured with this definition's options.
        """
        foreign_keys = (
            (self._foreign_key,) if self._foreign_key is not None else ()
        )
        return Column(
            self._name,
            self._type,
            *foreign_keys,
            nullable=self._nullable and not self._primary_key,
            primary_key=self._primary_key,
            autoincrement=self._autoincrement,
            unique=self._unique,
            index=self._index,
            comment=self._comment,
            server_default=(
                self._server_default
                if self._server_default is not None
                else self._default
            ),
        )


def _inspect_sync[InspectionT](
    service: DatabaseService,
    connection: str | None,
    inspect_value: Callable[[Inspector, str | None, str], InspectionT],
    table_name: str,
) -> InspectionT:
    """Run a typed schema inspection callback on a sync SQL connection.

    Args:
        service: Application Database service.
        connection: Optional selected logical connection.
        inspect_value: Typed callback that inspects the selected table.
        table_name: Safe table name or qualified name.

    Returns:
        The inspector callback result.
    """
    schema, name = _split_table_name(table_name)
    with service.session(connection) as session:
        inspector = inspect(session.connection())
        return inspect_value(inspector, schema, name)


async def _inspect_async[InspectionT](
    service: DatabaseService,
    connection: str | None,
    inspect_value: Callable[[Inspector, str | None, str], InspectionT],
    table_name: str,
) -> InspectionT:
    """Run schema inspection with SQLAlchemy's async run_sync bridge.

    Args:
        service: Application Database service.
        connection: Optional selected logical connection.
        inspect_value: Typed callback that inspects the selected table.
        table_name: Safe table name or qualified name.

    Returns:
        The inspector callback result.
    """
    schema, name = _split_table_name(table_name)
    async with service.session_async(connection) as session:
        async_connection = await session.connection()
        return await async_connection.run_sync(
            lambda sync_connection: inspect_value(
                inspect(sync_connection),
                schema,
                name,
            ),
        )


def _describe_table(
    inspector: Inspector,
    schema: str | None,
    table_name: str,
) -> TableDescription:
    """Build a detached description from one Inspector connection.

    Args:
        inspector: SQLAlchemy Inspector for the selected application session.
        schema: Optional schema containing the table.
        table_name: Table identifier without its schema qualifier.

    Returns:
        Reflected columns, indexes, and foreign-key values.

    Raises:
        DatabaseSchemaError: If the selected table or metadata is incomplete.
    """
    if not inspector.has_table(table_name, schema=schema):
        raise DatabaseSchemaError(_TABLE_DESCRIPTION_NOT_FOUND)

    primary_key_columns = set(
        inspector.get_pk_constraint(
            table_name,
            schema=schema,
        ).get("constrained_columns")
        or ()
    )
    columns = tuple(
        SchemaColumn(
            name=column["name"],
            type_name=str(column["type"]),
            nullable=column["nullable"],
            primary_key=column["name"] in primary_key_columns,
        )
        for column in inspector.get_columns(table_name, schema=schema)
    )
    indexes = tuple(
        SchemaIndex(
            name=index["name"],
            columns=tuple(
                column for column in index["column_names"] if column is not None
            ),
            unique=index["unique"],
        )
        for index in inspector.get_indexes(table_name, schema=schema)
    )
    foreign_keys: list[SchemaForeignKey] = []
    for foreign_key in inspector.get_foreign_keys(table_name, schema=schema):
        referred_table = foreign_key["referred_table"]
        foreign_keys.append(
            SchemaForeignKey(
                name=foreign_key["name"],
                columns=tuple(foreign_key["constrained_columns"] or ()),
                referred_table=referred_table,
                referred_columns=tuple(foreign_key["referred_columns"] or ()),
            ),
        )
    return TableDescription(
        name=table_name,
        schema=schema,
        columns=columns,
        indexes=indexes,
        foreign_keys=tuple(foreign_keys),
    )


def _drop_all_tables(connection: SQLConnection) -> None:
    """Reflect and drop tables through SQLAlchemy's dependency ordering.

    Args:
        connection: SQLAlchemy connection owned by one Database session.
    """
    metadata = MetaData()
    metadata.reflect(bind=connection)
    metadata.drop_all(bind=connection)


def _inspect_list_sync(
    service: DatabaseService,
    connection: str | None,
    schema: str | None,
    *,
    views: bool = False,
) -> list[str]:
    """List tables or views through one synchronous Inspector instance.

    Args:
        service: Application Database service.
        connection: Optional selected logical connection.
        schema: Optional safe schema name.
        views: Whether to return views instead of tables.

    Returns:
        Reflected table names.
    """
    with service.session(connection) as session:
        inspector = inspect(session.connection())
        if views:
            return inspector.get_view_names(schema=schema)
        return inspector.get_table_names(schema=schema)


async def _inspect_list_async(
    service: DatabaseService,
    connection: str | None,
    schema: str | None,
    *,
    views: bool = False,
) -> list[str]:
    """List tables or views through SQLAlchemy's async run_sync bridge.

    Args:
        service: Application Database service.
        connection: Optional selected logical connection.
        schema: Optional safe schema name.
        views: Whether to return views instead of tables.

    Returns:
        Reflected table names.
    """
    async with service.session_async(connection) as session:
        async_connection = await session.connection()

        def list_names(sync_connection: SQLConnection) -> list[str]:
            """Return selected object names on the sync inspection bridge.

            Args:
                sync_connection: Connection owned by the async session.

            Returns:
                Reflected table or view names.
            """
            inspector = inspect(sync_connection)
            if views:
                return inspector.get_view_names(schema=schema)
            return inspector.get_table_names(schema=schema)

        return await async_connection.run_sync(
            list_names,
        )


def _table_exists(
    connection: SQLConnection,
    schema: str | None,
    table_name: str,
) -> bool:
    """Check one table on the already-owned SQLAlchemy connection.

    Args:
        connection: Physical connection currently owned by the Unit of Work.
        schema: Optional validated schema name.
        table_name: Validated table name.

    Returns:
        Whether the selected table exists.
    """
    return inspect(connection).has_table(table_name, schema=schema)


def _split_table_name(table_name: str) -> tuple[str | None, str]:
    """Validate a table or schema-qualified identifier.

    Args:
        table_name: One table identifier or ``schema.table``.

    Returns:
        Optional schema and table name.
    """
    parts = table_name.split(".")
    if len(parts) == 1:
        _validate_identifier(parts[0])
        return None, parts[0]
    if len(parts) != _SCHEMA_PARTS:
        message = "A table may have one schema qualifier."
        raise DatabaseSchemaError(message)
    _validate_columns(parts)
    return parts[0], parts[1]


def _validate_columns(names: Sequence[str]) -> None:
    """Validate one or more SQL identifier names.

    Args:
        names: Identifiers supplied by application code.
    """
    if not names:
        message = "At least one column name is required."
        raise DatabaseSchemaError(message)
    for name in names:
        _validate_identifier(name)


def _validate_identifier(name: str) -> None:
    """Reject SQL identifiers outside the portable safe naming subset.

    Args:
        name: Identifier supplied by application code.

    Raises:
        DatabaseSchemaError: If the identifier is malformed or unsafe.
    """
    if not _IDENTIFIER.fullmatch(name):
        message = "The schema identifier is invalid."
        raise DatabaseSchemaError(message)


def _validate_optional_identifier(name: str | None) -> None:
    """Validate a present optional SQL identifier.

    Args:
        name: Optional identifier.
    """
    if name is not None:
        _validate_identifier(name)


def _validate_action(action: str | None) -> str | None:
    """Validate a foreign-key action from a narrow SQL keyword allowlist.

    Args:
        action: Optional ``ON DELETE`` or ``ON UPDATE`` action.

    Returns:
        The normalized supported SQL action.

    Raises:
        DatabaseSchemaError: If the action is not in the allowlist.
    """
    if action is None:
        return None
    normalized = action.strip().upper()
    allowed = {
        "CASCADE",
        "RESTRICT",
        "SET NULL",
        "SET DEFAULT",
        "NO ACTION",
    }
    if normalized not in allowed:
        message = "The foreign-key action is unsupported."
        raise DatabaseSchemaError(message)
    return normalized


def _index_name(table_name: str, columns: Sequence[str]) -> str:
    """Create a deterministic index identifier from safe names.

    Args:
        table_name: Table name without its schema qualifier.
        columns: Indexed column identifiers.

    Returns:
        A deterministic index name.
    """
    return "_".join((_DEFAULT_INDEX_PREFIX, table_name, *columns))


__all__ = [
    "Blueprint",
    "ColumnDefinition",
    "Schema",
    "SchemaColumn",
    "SchemaForeignKey",
    "SchemaIndex",
    "TableDescription",
    "use_migration_operations",
]
