"""Expose the native Alembic command integration.

Applications supply their own Alembic configuration and revisions.
"""

from titanspan.database.migrations.migrator import Migrator

__all__ = ["Migrator"]
