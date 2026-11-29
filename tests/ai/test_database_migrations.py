"""Exercise Alembic commands against PostgreSQL.

The migration uses a native Alembic environment and revision file.
"""

from os import environ
from pathlib import Path

import anyio
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from titanspan import Application
from titanspan.database import DatabaseProvider
from titanspan.database.migrations import Migrator

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


def _initialize_migrations(folder: Path) -> Config:
    """Prepare a native migration directory with one revision.

    Args:
        folder: Temporary Alembic project directory.

    Returns:
        Alembic configuration for the generated environment.
    """
    ini = folder / "alembic.ini"
    migrations = folder / "migrations"
    command.init(Config(str(ini)), str(migrations))
    config = Config(str(ini))
    config.set_main_option("script_location", str(migrations))
    (migrations / "env.py").write_text(
        """from alembic import context
from sqlalchemy import create_engine

engine = create_engine(context.config.get_main_option("sqlalchemy.url"))
with engine.begin() as connection:
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()
""",
        encoding="utf-8",
    )
    (migrations / "versions" / "create_smoke.py").write_text(
        """from alembic import op
import sqlalchemy as sa

revision = "smoke"
down_revision = None

def upgrade():
    op.create_table(
        "smoke_migrated", sa.Column("id", sa.Integer, primary_key=True),
    )

def downgrade():
    op.drop_table("smoke_migrated")
""",
        encoding="utf-8",
    )
    return config


async def test_native_migrations(tmp_path: Path) -> None:
    """Create a revision and run upgrade, status, and downgrade.

    Check the table before and after the Alembic rollback.
    """
    url = environ["TITANSPAN_SMOKE_POSTGRES"].replace(
        "postgresql:",
        "postgresql+psycopg:",
    )
    config = await anyio.to_thread.run_sync(_initialize_migrations, tmp_path)
    migrator = Migrator(config, url)
    await anyio.to_thread.run_sync(migrator.upgrade)
    await anyio.to_thread.run_sync(migrator.current)
    await anyio.to_thread.run_sync(migrator.revision, "next migration")
    async with Application(providers=(DatabaseProvider(url),)) as app:
        engine = await app.services.get(AsyncEngine)
        statement = text("SELECT to_regclass('smoke_migrated')")
        async with engine.connect() as connection:
            table = await connection.scalar(statement)
            assert table is not None
        await anyio.to_thread.run_sync(migrator.downgrade, "base")
        async with engine.connect() as connection:
            assert (await connection.execute(statement)).scalar_one() is None
