"""Create the owned maintenance test schema.

The framework delegates declaration execution to native Alembic.
"""

from titancore.database.schema import Blueprint
from titancore.facades import Schema

revision = "feature_1"
down_revision = None


def accounts(table: Blueprint) -> None:
    """Declare application account fields.

    Args:
        table: Framework fluent schema declaration.
    """
    table.id()
    table.string("email").unique()
    table.string("password")
    table.boolean("active").default(True)
    table.vector("embedding", 3).nullable()
    table.timestamp("created_at").use_current()


def upgrade() -> None:
    """Create the fixture table in the owned schema.

    PostgreSQL extensions are supplied by the test infrastructure.
    """
    Schema.create("maintenance_accounts", accounts)


def downgrade() -> None:
    """Remove only the application fixture table.

    Shared database objects remain untouched.
    """
    Schema.drop_if_exists("maintenance_accounts")
