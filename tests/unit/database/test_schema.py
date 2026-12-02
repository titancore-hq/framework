"""Verify schema declarations delegate SQL generation to Alembic.

Offline PostgreSQL compilation requires no alternate database backend.
"""

from io import StringIO

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations

from titancore.database.schema import Blueprint, Builder

pytestmark = pytest.mark.unit


def test_blueprint_compiles_postgres_types_and_constraints() -> None:
    """Compile fluent columns and indexes through the native PostgreSQL DDL.

    SQLAlchemy and Alembic own quoting and dialect mechanics.
    """
    output = StringIO()
    operations = Operations(
        MigrationContext.configure(
            dialect_name="postgresql",
            opts={
                "as_sql": True,
                "output_buffer": output,
            },
        )
    )

    def columns(table: Blueprint) -> None:
        """Declare representative application schema features.

        Args:
            table: Framework schema declaration.
        """
        table.id()
        table.string("name").unique()
        table.string("optional").nullable().default("demo")
        table.text("body")
        table.boolean("active").default(True)
        table.integer("count").default(0)
        table.uuid("public_id").index()
        table.date("published")
        table.jsonb("metadata")
        table.vector("embedding", 3)
        table.foreign_id("owner_id").constrained("owners").cascade_on_delete()
        table.timestamps()
        table.unique(["name", "public_id"])
        table.index(
            ["embedding"],
            name="vector_hnsw",
            using="hnsw",
            operators={"embedding": "vector_cosine_ops"},
        )
        table.check("count >= 0")

    builder = Builder(operations)
    builder.create("posts", columns)
    builder.table("posts", lambda table: table.drop_column("optional"))
    builder.table(
        "posts",
        lambda table: (
            table.string("code").unique(),
            table.integer("alternate_key").primary(),
            table.unique(["name", "public_id"]),
            table.check("count < 100"),
            table.string("name").change(),
            table.string("code").default("changed").change(),
        ),
    )
    builder.drop_if_exists("posts")
    sql = output.getvalue()
    for fragment in (
        "CREATE TABLE posts",
        "VECTOR(3)",
        "ON DELETE CASCADE",
        "CREATE INDEX vector_hnsw",
        "USING hnsw",
        "DROP COLUMN optional",
        "DROP TABLE IF EXISTS posts",
    ):
        assert fragment in sql


def test_schema_requires_foreign_key_before_cascading() -> None:
    """Reject an invalid fluent chain before executing any database operation.

    A cascade cannot be attached to an undeclared reference.
    """
    with pytest.raises(ValueError, match="constrained"):
        Blueprint("posts").foreign_id("owner_id").cascade_on_delete()
