"""Verify schema inspection and renames against PostgreSQL.

SQLAlchemy and Alembic own dialect inspection and DDL execution.
"""

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine

from titancore.database.schema import Blueprint
from titancore.facades import Schema

pytestmark = pytest.mark.integration


def test_schema_helpers(isolated_postgres_url: str) -> None:
    """Inspect, rename and remove an application table.

    Args:
        isolated_postgres_url: Owned PostgreSQL schema URL.
    """
    engine = create_engine(isolated_postgres_url)

    def columns(table: Blueprint) -> None:
        """Declare native fixture columns.

        Args:
            table: Schema declaration adapter.
        """
        table.id()
        table.string("before")

    try:
        with engine.begin() as connection:
            context = MigrationContext.configure(connection)
            with Operations.context(context):
                Schema.create("schema_helpers", columns)
                assert Schema.has_table("schema_helpers")
                assert "schema_helpers" in Schema.get_tables()
                assert Schema.has_column("schema_helpers", "BEFORE")
                assert Schema.has_columns("schema_helpers", ["ID", "before"])
                assert not Schema.has_columns(
                    "schema_helpers", ["id", "missing"]
                )
                assert Schema.has_columns("schema_helpers", [])
                assert not Schema.has_column("missing_table", "id")
                assert not Schema.has_columns("missing_table", ["id"])
                assert Schema.get_column_listing("missing_table") == []
                Schema.rename_column("schema_helpers", "before", "after")
                assert Schema.get_column_listing("schema_helpers") == [
                    "id",
                    "after",
                ]
                Schema.rename("schema_helpers", "renamed_helpers")
                assert not Schema.has_table("schema_helpers")
                Schema.drop("renamed_helpers")
                assert not Schema.has_table("renamed_helpers")
    finally:
        engine.dispose()
