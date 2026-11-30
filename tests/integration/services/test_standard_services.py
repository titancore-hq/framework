"""Verify the framework's standard bootstrap through its public facades.

The memory store must be scoped to the application's native container.
"""

import json
from asyncio import sleep
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from pydantic import JsonValue

from titanspan.collections import Collection, collect
from titanspan.concurrency import Concurrent
from titanspan.facades import Cache, Config, Event, Log, Storage
from titanspan.foundation import ApplicationSettings, bootstrap
from titanspan.logging import LogManager, MemoryLogDriver

if TYPE_CHECKING:
    from collections.abc import Mapping

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


async def test_configuration_and_memory_cache_are_application_owned() -> None:
    """Resolve settings and cache through the same active application scope.

    A second application must start with an empty cache.
    """
    settings = ApplicationSettings()
    async with bootstrap(settings):
        assert Config.get("app.name") == "Titanspan"
        assert Config.get("ai.model", default=None) is None
        await Cache.put("document", {"title": "Local"}, ttl=60)
        assert await Cache.get("document") == {"title": "Local"}
        assert await Cache.has("document")
        assert await Cache.forget("document")
        assert not await Cache.has("document")

    async with bootstrap(settings):
        assert await Cache.get("document") is None


async def test_standard_bootstrap_composes_events_storage_and_logging(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Use application settings to configure the local service boundaries.

    Each scoped logger gets its own execution context.
    """
    monkeypatch.setenv("APP__NAME", "Configured")
    monkeypatch.setenv("JSON_LOGS", "true")
    monkeypatch.setenv("STORAGE_ROOT", str(tmp_path / "disk"))
    other = tmp_path / "outside.txt"
    other.write_bytes(b"outside")
    events: list[str] = []

    async def listener(event: str) -> None:
        """Record the event received through Blinker.

        Preserve application signal identity.
        """
        events.append(event)

    async with bootstrap() as app:
        assert Config.get("app.name") == "Configured"
        assert Config.get("missing.field", default="fallback") == "fallback"
        assert Config.get("app.name.missing", default=1) == 1
        Event.listen(str, listener)
        await Event.dispatch("ready")
        assert events == ["ready"]
        disk = await Storage.disk()
        await disk.put("documents/report.txt", b"local")
        assert await disk.exists("documents/report.txt")
        assert await disk.get("documents/report.txt") == b"local"
        for invalid in ("../outside.txt", str(other), "."):
            with pytest.raises(ValueError, match="Storage paths"):
                await disk.get(invalid)
        (tmp_path / "disk" / "escape").symlink_to(other)
        with pytest.raises(ValueError, match="inside the disk"):
            await disk.get("escape")
        await disk.delete("documents/report.txt")
        assert not await disk.exists("documents/report.txt")
        with pytest.raises(ValueError, match="local"):
            await Storage.disk("remote")
        Log.info("application started")
        async with app.scope():
            Log.debug("execution debug")
            Log.warning("execution warning")
            Log.error("execution error")
        Log.info("application resumed")

    messages = [
        json.loads(line) for line in capsys.readouterr().err.splitlines()
    ]
    assert (
        messages[0]["context"]["execution_id"]
        == messages[-1]["context"]["execution_id"]
    )
    assert (
        messages[0]["context"]["execution_id"]
        != messages[1]["context"]["execution_id"]
    )


async def test_logging_facade_uses_redacted_writer_and_closes_resources() -> (
    None
):
    """Route native Structlog calls through the app-owned safe writer.

    The logging manager closes its resolved channel during app shutdown.
    """
    settings = ApplicationSettings(
        logging={"channels": {"default": {"driver": "memory"}}}
    )
    app = bootstrap(settings)

    async with app:
        manager = await app.make(LogManager)
        driver = manager.channel().channel.driver
        assert isinstance(driver, MemoryLogDriver)

        fields = {"access_token": "private-value"}
        Log.native().info("credential checked", **fields)

        record = driver.records[0]
        assert record.message == "credential checked"
        assert "private-value" not in repr(record.context)

    assert driver.closed


async def test_cache_remember_and_expiration() -> None:
    """Use the bounded native store for caching an asynchronous result.

    Verify the cache hit and expiration paths.
    """
    calls = 0

    async def load() -> JsonValue:
        """Produce a deterministic value on a cache miss.

        Count calls to detect unintended repeat loading.
        """
        nonlocal calls
        calls += 1
        return ["document"]

    async with bootstrap():
        assert await Cache.remember("document", ttl=1, callback=load) == [
            "document",
        ]
        assert await Cache.remember("document", ttl=1, callback=load) == [
            "document",
        ]
        assert calls == 1
        local = await Cache.store("memory")
        assert await local.has("document")
        await sleep(1.05)
        assert await local.get("document") is None
        await Cache.put("another", True, ttl=10)
        await Cache.clear()
        assert not await Cache.has("another")


async def test_native_collection_and_concurrency_helpers() -> None:
    """Compose typed collection operations and ordered async tasks.

    Concurrent completion preserves the argument order.
    """
    values_to_collect = [3, 2, 2, 1]
    items = collect(values_to_collect).filter(lambda item: item > 0)
    assert items.count() == len(values_to_collect)
    assert items.reject(lambda item: item == 1).first() == values_to_collect[0]
    assert items.unique().sort().map(str).all() == ["1", "2", "3"]
    assert items.sort(key=lambda item: -item).all() == [3, 2, 2, 1]
    groups = items.group_by(lambda item: item % 2)
    assert {key: group.all() for key, group in groups.items()} == {
        1: [3, 1],
        0: [2, 2],
    }
    values: Collection[Mapping[str, str]] = collect([{"name": "Ada"}])
    assert values.pluck("name").all() == ["Ada"]

    async def later() -> int:
        """Return the first result after yielding control.

        Force tasks to complete in the opposite order.
        """
        await sleep(0.01)
        return 1

    async def sooner() -> int:
        """Return the second result immediately.

        Its position follows the operation order.
        """
        return 2

    assert await Concurrent.run(later, sooner) == [1, 2]
