"""Exercise native table alterations and server-default changes.

The first revision remains the schema's rollback target.
"""

from titancore.facades import Schema

revision = "feature_2"
down_revision = "feature_1"


def upgrade() -> None:
    """Add a column before dropping its temporary backfill default.

    Existing rows retain their backfilled value.
    """
    Schema.table(
        "maintenance_accounts",
        lambda table: table.string("label").nullable().default("fixture"),
    )
    Schema.table(
        "maintenance_accounts",
        lambda table: table.string("label").nullable().default(None).change(),
    )


def downgrade() -> None:
    """Reverse the added column through the schema facade.

    Existing account rows remain intact.
    """
    Schema.table(
        "maintenance_accounts", lambda table: table.drop_column("label")
    )
