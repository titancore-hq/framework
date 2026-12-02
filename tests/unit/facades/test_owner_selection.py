"""Verify consistent owner selection across resource facades.

Standalone resources must never override a selected application.
"""

from pathlib import Path

import pytest
from tests.unit.facades.falsy_container import FalsyContainer

from titancore.cache import Repository
from titancore.container import Container
from titancore.contracts.cache import CacheRepository
from titancore.contracts.database import Database as DatabaseContract
from titancore.database import Database
from titancore.facades import DB, App, Cache, Log
from titancore.logging import LogManager

pytestmark = [pytest.mark.unit, pytest.mark.anyio]


async def test_resource_facades_prefer_ambient_application(
    tmp_path: Path,
) -> None:
    """Resolve cache, database, and logging from the ambient owner.

    Args:
        tmp_path: Isolated logging root.
    """
    previous = App.current_application()
    container = Container()
    cache = Repository("redis://localhost:6379/15", prefix="selected")
    database = Database("postgresql+psycopg://localhost/titancore_test")
    log = LogManager(tmp_path)
    fallback_cache = Repository("redis://localhost:6379/15", prefix="other")
    fallback_database = Database(
        "postgresql+psycopg://localhost/titancore_test"
    )
    fallback_log = LogManager(tmp_path)
    container.instance(CacheRepository, cache)
    container.instance(DatabaseContract, database)
    container.instance(LogManager, log)
    Cache.set_repository(fallback_cache)
    DB.set_database(fallback_database)
    Log.set_manager(fallback_log)
    App.set_application(container)
    try:
        assert await Cache.repository() is cache
        assert await DB.database() is database
        assert Log.manager() is log
    finally:
        Cache.set_repository(None)
        DB.set_database(None)
        Log.set_manager(None)
        App.set_application(previous)
        await container.shutdown()
        await cache.close()
        await fallback_cache.close()
        await database.dispose()
        await fallback_database.dispose()
        log.close()
        fallback_log.close()


async def test_scoped_falsy_container_remains_selected() -> None:
    """Keep an explicitly selected container regardless of truth value.

    The ambient owner is restored when the context exits.
    """
    previous = App.current_application()
    ambient = Container()
    scoped = FalsyContainer()
    App.set_application(ambient)
    try:
        with App.using(scoped):
            assert App.current_application() is scoped
            assert App.application() is scoped
        assert App.application() is ambient
    finally:
        App.set_application(previous)
        await ambient.shutdown()
        await scoped.shutdown()
