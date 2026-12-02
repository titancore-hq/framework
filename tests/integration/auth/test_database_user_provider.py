"""Verify account lookup uses configured native ORM models and constraints.

Only trusted configured fields can enter account credential queries.
"""

from pathlib import Path

import pytest
from tests.fixtures.account_factory import AccountFactory
from tests.fixtures.maintenance_account import MaintenanceAccount

from titancore.auth import DatabaseUserProvider
from titancore.config import Repository
from titancore.database import Database
from titancore.database.migrations import Migrator

pytestmark = [pytest.mark.integration, pytest.mark.anyio]
MIGRATIONS = Path(__file__).parents[2] / "fixtures/feature_migrations"


async def test_database_accounts_apply_trusted_eligibility(
    isolated_postgres_url: str,
) -> None:
    """Resolve integer JWT subjects and deny invalid or inactive identities.

    Args:
        isolated_postgres_url: Owned PostgreSQL schema URL.
    """
    database = Database(isolated_postgres_url)
    config = Repository(
        {
            "auth": {
                "providers": {
                    "users": {
                        "model": MaintenanceAccount,
                        "credentials": ["email"],
                        "conditions": {"active": True},
                    }
                }
            }
        }
    )
    provider = DatabaseUserProvider(database, config)
    try:
        await Migrator(database, MIGRATIONS).migrate()
        active = await AccountFactory().state({"active": True}).create(database)
        inactive = await AccountFactory().create(database)
        assert isinstance(active, MaintenanceAccount)
        assert isinstance(inactive, MaintenanceAccount)
        found = await provider.retrieve_by_id(str(active.id))
        assert found is not None
        assert found.get_auth_identifier() == str(active.id)
        assert await provider.retrieve_by_id(str(inactive.id)) is None
        assert await provider.retrieve_by_id("not-an-integer") is None
        assert await provider.retrieve_by_credentials({}) is None
        assert await provider.retrieve_by_credentials({"email": []}) is None
        assert await provider.retrieve_by_credentials({"email": True}) is None
        assert (
            await provider.retrieve_by_credentials({"role": "administrator"})
            is None
        )
        assert (
            await provider.retrieve_by_credentials({"email": inactive.email})
            is None
        )
        match = await provider.retrieve_by_credentials(
            {
                "email": active.email,
                "password": "excluded",  # pragma: allowlist secret
            }
        )
        assert match is not None
        assert match.get_auth_identifier() == str(active.id)
    finally:
        await database.dispose()
