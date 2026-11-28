"""Verify schema construction through SQLAlchemy and Alembic APIs.

These tests apply real DDL to isolated application-owned SQLite databases.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

import anyio
import pytest
from sqlalchemy import String

from titanspan.database import DatabaseServiceProvider, Schema
from titanspan.database.exceptions import DatabaseSchemaError
from titanspan.facades.database import DB
from titanspan.foundation import Application

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

pytestmark = [pytest.mark.integration, pytest.mark.anyio]
_SCHEMA_BODY_FAILURE = "schema body failed"
_EXPECTED_BATCH_ALTER_ROW_COUNT = 2


@pytest.fixture
def application(tmp_path: Path) -> Application:
    """Create an application with a temporary SQLite database.

    Args:
        tmp_path: Test-owned application directory.

    Returns:
        An application with the native Database provider.
    """
    return Application(
        base_path=tmp_path,
        config={
            "database": {
                "default": "sqlite",
                "connections": {
                    "sqlite": {
                        "driver": "sqlite",
                        "database": "database/schema.sqlite",
                    },
                },
            },
        },
        service_providers=(DatabaseServiceProvider(),),
    )


async def test_async_schema_create_alter_and_inspection(
    application: Application,
) -> None:
    """Create and alter tables through native async schema builders.

    Args:
        application: Isolated application fixture.
    """
    async with application:
        async with Schema.create("users") as table:
            table.id()
            table.string("email", length=320).unique()
            table.boolean("active").default(True)
            table.timestamps()

        assert await Schema.has_table_async("users")
        assert await Schema.has_column_async("users", "email")
        assert await Schema.list_tables_async() == ["users"]

        async with Schema.alter("users") as table:
            table.string("display_name", length=120).nullable()

        assert await Schema.has_column_async("users", "display_name")
        assert await Schema.has_columns_async(
            "users",
            ("email", "display_name"),
        )
        assert await Schema.list_columns_async("users") == [
            "id",
            "email",
            "active",
            "created_at",
            "updated_at",
            "display_name",
        ]
        await DB.table("users").insert_async(
            {"email": "ada@example.test", "active": True},
        )
        assert await DB.table("users").count_async() == 1


async def test_sqlite_batch_alter_preserves_rows_and_updates_column(
    application: Application,
) -> None:
    """Rebuild SQLite tables when altering type and nullability.

    Args:
        application: Isolated application fixture.
    """
    async with application:
        async with Schema.create("batch_alter_rows") as table:
            table.id()
            table.string("label", length=32)
        await DB.table("batch_alter_rows").insert_async(
            {"label": "retained"},
        )

        async with Schema.alter("batch_alter_rows") as table:
            table.alter_column(
                "label",
                existing_type=String(32),
                type_=String(64),
                nullable=True,
            )

        labels = await (
            DB.table("batch_alter_rows").order_by("id").pluck_async("label")
        )
        assert labels == ["retained"]
        await DB.table("batch_alter_rows").insert_async({"label": None})
        assert (
            await DB.table("batch_alter_rows").count_async()
            == _EXPECTED_BATCH_ALTER_ROW_COUNT
        )


async def test_async_schema_view_and_table_descriptions(
    application: Application,
) -> None:
    """Reflect view and table metadata through async schema APIs.

    Args:
        application: Isolated application fixture.
    """
    async with application:
        async with Schema.create("described_rows") as table:
            table.id()
            table.string("name", length=32)
        await DB.statement_async(
            "CREATE VIEW described_view AS SELECT id FROM described_rows",
        )

        assert await Schema.list_views_async() == ["described_view"]
        description = await Schema.describe_table_async("described_rows")
        assert [column.name for column in description.columns] == [
            "id",
            "name",
        ]

        with pytest.raises(DatabaseSchemaError, match="does not exist"):
            await Schema.describe_table_async("missing_rows")


async def test_table_comments_fail_explicitly_on_unsupported_sqlite(
    application: Application,
) -> None:
    """Reject table comments when SQLite cannot apply the DDL operation.

    Args:
        application: Isolated application fixture.
    """
    async with application:
        table = Schema.create("unsupported_table_comments")
        table.id()
        table.comment("Unsupported comment")
        with pytest.raises(
            DatabaseSchemaError,
            match="does not support table comments",
        ):
            await table.apply_async()

        assert not await Schema.has_table_async("unsupported_table_comments")


async def test_column_comment_changes_fail_explicitly_on_unsupported_sqlite(
    application: Application,
) -> None:
    """Reject unsupported column comment alterations before issuing DDL.

    Args:
        application: Isolated application fixture.
    """
    async with application:
        async with Schema.create("unsupported_column_comments") as table:
            table.id()
            table.string("name", length=32)

        alteration = Schema.alter("unsupported_column_comments")
        alteration.alter_column(
            "name",
            existing_type=String(32),
            comment="Unsupported column comment",
        )
        with pytest.raises(
            DatabaseSchemaError,
            match="does not support column comments",
        ):
            await alteration.apply_async()

        assert await Schema.has_column_async(
            "unsupported_column_comments",
            "name",
        )


async def test_column_alteration_rejects_unknown_runtime_options(
    application: Application,
) -> None:
    """Reject unexpected kwargs supplied by untyped application code.

    Args:
        application: Isolated application fixture.
    """
    async with application:
        # Emulate dynamic kwargs that bypass the TypedDict type check.
        alter_column = cast(
            "Callable[..., object]",
            Schema.alter("uncreated_table").alter_column,
        )
        with pytest.raises(
            DatabaseSchemaError,
            match="Unsupported column alteration option",
        ):
            alter_column(
                "name",
                existing_type=String(32),
                unknown="value",
            )


async def test_drop_all_tables_respects_foreign_key_order(
    application: Application,
) -> None:
    """Drop related SQLite tables through SQLAlchemy metadata ordering.

    Args:
        application: Isolated application fixture.
    """
    async with application:
        async with Schema.create("drop_parents") as table:
            table.id()
        async with Schema.create("drop_children") as table:
            table.id()
            table.foreign_id("parent_id")
            table.foreign("parent_id", references="drop_parents")

        assert await Schema.list_tables_async() == [
            "drop_children",
            "drop_parents",
        ]
        await Schema.drop_all_async()
        assert await Schema.list_tables_async() == []


async def test_schema_indexes_foreign_keys_and_morph_columns(
    application: Application,
) -> None:
    """Create and inspect conventional database constraints and columns.

    Args:
        application: Isolated application fixture.
    """
    async with application:
        async with Schema.create("accounts") as table:
            table.id()
            table.string("email").index()

        async with Schema.create("comments") as table:
            table.id()
            table.foreign_id("account_id").references("accounts")
            table.morphs("commentable")

        assert await Schema.has_index_async(
            "accounts",
            "ix_accounts_email",
        )
        assert await Schema.has_foreign_key_async(
            "comments",
            "account_id",
            "accounts",
        )
        assert await Schema.has_columns_async(
            "comments",
            ("commentable_type", "commentable_id"),
        )

        async with Schema.alter("accounts") as table:
            table.drop_index("ix_accounts_email")

        assert not await Schema.has_index_async(
            "accounts",
            "ix_accounts_email",
        )


async def test_sync_schema_operations_use_the_application_session(
    application: Application,
) -> None:
    """Keep synchronous schema changes inside the sync Unit of Work.

    Args:
        application: Isolated application fixture.
    """
    async with application:
        await anyio.to_thread.run_sync(_create_sync_table)

        assert await Schema.has_table_async("sync_entries")


async def test_schema_context_does_not_apply_after_body_failure(
    application: Application,
) -> None:
    """Avoid applying partially declared DDL when builder code raises.

    Args:
        application: Isolated application fixture.
    """
    async with application:
        with pytest.raises(RuntimeError, match=_SCHEMA_BODY_FAILURE):
            await _raise_inside_schema_context()

        assert not await Schema.has_table_async("discarded")


async def _raise_inside_schema_context() -> None:
    """Raise inside a schema declaration before the async context exits.
    """  # fmt: skip
    async with Schema.create("discarded") as table:
        table.id()
        raise RuntimeError(_SCHEMA_BODY_FAILURE)


def _create_sync_table() -> None:
    """Create a table through the sync schema facade in a worker thread.
    """  # fmt: skip
    with Schema.create("sync_entries") as table:
        table.id()
        table.string("name").nullable()
