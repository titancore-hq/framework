"""Create test tables with a native pgvector column.

This migration verifies Alembic, PostgreSQL, Psycopg, and pgvector together.
"""

import sqlalchemy as sa
from alembic import op

# pgvector-python exposes runtime SQLAlchemy types without Pyright stubs.
from pgvector.sqlalchemy import (  # pyright: ignore[reportMissingTypeStubs]
    VECTOR,
)

revision = "0001_test_models"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create the pgvector extension and test model tables.

    PostgreSQL's test role owns the isolated CI database and can enable the
    already-installed extension.
    """
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table(
        "authors",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(), nullable=False),
    )
    op.create_table(
        "articles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("author_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column(  # pyright: ignore[reportUnknownArgumentType]
            "embedding",
            VECTOR(3),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["author_id"], ["authors.id"]),
    )


def downgrade() -> None:
    """Drop the test tables while preserving the shared pgvector extension.

    The test database may be reused by a developer with other vector tables.
    """
    op.drop_table("articles")
    op.drop_table("authors")
