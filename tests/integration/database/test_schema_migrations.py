"""Verify actual PostgreSQL migrations and factory writes.

Alembic owns revision bookkeeping and SQLAlchemy owns model persistence.
"""

from pathlib import Path

import pytest
from sqlalchemy.exc import IntegrityError
from tests.fixtures.account_factory import AccountFactory
from tests.fixtures.maintenance_account import MaintenanceAccount

from titancore.database import Database
from titancore.database.migrations import Migrator

pytestmark = [pytest.mark.integration, pytest.mark.anyio]
MIGRATIONS = Path(__file__).parents[2] / "fixtures/feature_migrations"
EXPECTED_ACCOUNTS = 2


async def test_migrate_factory_rollback_and_reapply(
    isolated_postgres_url: str,
) -> None:
    """Retain ORM writes and native revision state across maintenance commands.

    Args:
        isolated_postgres_url: Owned PostgreSQL schema URL.
    """
    database = Database(isolated_postgres_url)
    migrator = Migrator(database, MIGRATIONS)
    try:
        assert await migrator.status() == ()
        await migrator.migrate()
        assert await migrator.status() == ("feature_2",)
        accounts = (
            await AccountFactory().count(EXPECTED_ACCOUNTS).create(database)
        )
        assert isinstance(accounts, list)
        assert all(account.id > 0 for account in accounts)
        created: list[int] = []
        single = (
            await AccountFactory()
            .after_making(lambda account: setattr(account, "active", True))
            .after_creating(lambda account: created.append(account.id))
            .create(database)
        )
        assert isinstance(single, MaintenanceAccount)
        assert single.id > 0
        assert single.active
        assert created == [single.id]
        with pytest.raises(IntegrityError):
            await (
                AccountFactory()
                .state(
                    {
                        "id": single.id,
                        "email": "replacement@example.test",
                    }
                )
                .create(database)
            )
        async with database.session() as unit:
            retained = (
                await unit.query(MaintenanceAccount)
                .where("id", single.id)
                .first()
            )
            assert retained is not None
            assert retained.email == single.email
        async with database.session() as unit:
            assert (
                await unit.query(MaintenanceAccount)
                .where("active", False)
                .exists()
            )
        await migrator.rollback()
        assert await migrator.status() == ("feature_1",)
        await migrator.migrate()
        assert await migrator.status() == ("feature_2",)
        with pytest.raises(ValueError, match="positive"):
            await migrator.rollback(0)
        await migrator.rollback(EXPECTED_ACCOUNTS)
        assert await migrator.status() == ()
        await migrator.rollback_batch()
    finally:
        await database.dispose()


async def test_native_invocation_batches(isolated_postgres_url: str) -> None:
    """Reverse only revisions applied by the last successful invocation.

    Args:
        isolated_postgres_url: Owned PostgreSQL schema URL.
    """
    database = Database(isolated_postgres_url)
    migrator = Migrator(database, MIGRATIONS)
    try:
        await migrator.migrate("feature_1")
        await migrator.migrate()
        await migrator.rollback_batch()
        assert await migrator.status() == ("feature_1",)
        await migrator.rollback_batch()
        assert await migrator.status() == ()
        await migrator.migrate()
        await migrator.rollback_batch()
        assert await migrator.status() == ()
        await migrator.rollback_batch()
    finally:
        await database.dispose()
