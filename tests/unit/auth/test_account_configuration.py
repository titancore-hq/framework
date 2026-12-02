"""Verify invalid account configuration fails before a database lookup.

Native connections remain lazy during configuration validation.
"""

import pytest
from tests.fixtures.maintenance_account import MaintenanceAccount

from titancore.auth import DatabaseUserProvider
from titancore.config import Repository
from titancore.database import Database

pytestmark = [pytest.mark.unit, pytest.mark.anyio]


@pytest.mark.parametrize(
    "settings",
    [
        {},
        {"providers": {"users": {"model": object}}},
        {
            "providers": {
                "users": {"model": MaintenanceAccount, "conditions": []}
            }
        },
    ],
)
async def test_invalid_account_model_and_conditions(
    settings: dict[str, object],
) -> None:
    """Reject incompatible models and eligibility declarations.

    Args:
        settings: Invalid trusted application configuration.
    """
    database = Database("postgresql+psycopg://localhost/unused")
    try:
        with pytest.raises(TypeError, match=r"auth model|eligibility"):
            DatabaseUserProvider(database, Repository({"auth": settings}))
    finally:
        await database.dispose()
