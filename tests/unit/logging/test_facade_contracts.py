"""Exercise the facade as the application-facing logging entry point.

Facade tests bind an application manager explicitly and observe native
records, context scopes, fake assertions, and lifecycle operations.
"""

import logging
from collections.abc import AsyncIterator

import pytest

from titanspan.facades import Log
from titanspan.foundation import Application, ApplicationSettings
from titanspan.logging import (
    LoggingServiceProvider,
    LogLevel,
    LogManager,
    MemoryLogDriver,
)

pytestmark = pytest.mark.unit
_EXCEPTION_MESSAGE = "captured facade exception"


@pytest.fixture
async def active_manager() -> AsyncIterator[LogManager]:
    """Bind an isolated native manager during one application scope.

    Each declared channel uses the real bounded memory driver.
    """
    settings = ApplicationSettings(
        logging={
            "channels": {
                name: {"driver": "memory"}
                for name in ("default", "worker", "first", "second")
            },
        },
    )
    application = Application(
        settings=settings,
        providers=(LoggingServiceProvider(),),
    )
    async with application:
        yield await application.make(LogManager)


def _memory_driver(manager: LogManager, name: str) -> MemoryLogDriver:
    """Return one resolved memory destination for record assertions.

    Args:
        manager: Active application's native logging manager.
        name: Configured channel name.

    Returns:
        The channel's bounded memory driver.
    """
    driver = manager.channel(name).channel.driver
    assert isinstance(driver, MemoryLogDriver)
    return driver


@pytest.mark.anyio
async def test_facade_resolves_channels_builds_stacks_and_bridges_records(
    active_manager: LogManager,
) -> None:
    """Resolve destinations and route native and standard records.

    The facade must preserve manager-owned logger identity.
    """
    manager = active_manager
    default_driver = _memory_driver(manager, "default")
    worker_driver = _memory_driver(manager, "worker")
    first_driver = _memory_driver(manager, "first")
    second_driver = _memory_driver(manager, "second")
    default_logger = Log.channel()
    assert Log.manager() is manager
    assert Log.channel() is default_logger
    worker_logger = Log.channel("worker")
    assert worker_logger is manager.channel("worker")

    Log.set_default_channel("worker")
    assert Log.get_default_channel() == "worker"
    Log.set_default_channel("default")
    assert Log.get_default_channel() == "default"
    Log.log(LogLevel.NOTICE, "facade log", origin="facade")
    Log.exception(
        "facade exception",
        exception=ValueError(_EXCEPTION_MESSAGE),
    )
    assert Log.get_channels()["default"] is default_logger
    assert Log.get_channels()["default"] is default_logger

    built = Log.build({"driver": "memory", "name": "on-demand"})
    with built:
        built.info("built logger")
    stacked = Log.stack(["first", "second"], channel="fanout")
    stacked.info("stacked logger")
    bridge = Log.bridge_standard_logger(
        "titanspan.tests.facade-contract",
    )
    logging.getLogger("titanspan.tests.facade-contract").warning(
        "bridged record",
    )
    bridge.close()

    assert [record.message for record in default_driver.records] == [
        "facade log",
        "facade exception",
        "bridged record",
    ]
    assert worker_driver.records == ()
    assert first_driver.records[0].channel == "first"
    assert second_driver.records[0].channel == "second"


@pytest.mark.anyio
async def test_facade_context_fakes_and_cache_lifecycle(
    active_manager: LogManager,
) -> None:
    """Restore context and capture records through fake assertions.

    Fake assertions must observe records written through the active manager.
    """
    manager = active_manager
    execution_id = Log.get_context()["execution_id"]
    Log.with_context(request_id="request-1")
    Log.share_context(tenant_id="tenant-1")
    assert Log.get_context() == {
        "execution_id": execution_id,
        "request_id": "request-1",
        "tenant_id": "tenant-1",
    }
    Log.with_context(trace_id="trace-1")
    assert Log.get_context()["trace_id"] == "trace-1"
    Log.without_context("trace_id")
    Log.without_context("request_id")
    assert Log.get_context() == {
        "execution_id": execution_id,
        "tenant_id": "tenant-1",
    }
    Log.flush_shared_context()
    Log.flush_context()
    Log.flush_shared_context()
    assert Log.shared_context() == {}

    with Log.context(workflow_id="workflow-1"):
        Log.info("temporary context")
        assert Log.get_context() == {
            "execution_id": execution_id,
            "workflow_id": "workflow-1",
        }
    assert Log.get_context() == {"execution_id": execution_id}

    Log.forget_channel("worker")
    Log.forget_channel("first")
    Log.forget_channels()
    Log.forget_channels()
    assert Log.get_channels() == {}
    Log.channel().info("fresh channel")
    Log.flush()

    with Log.fake() as fake:
        Log.assert_nothing_logged()
        Log.assert_nothing_logged()
        Log.info("captured", test_case="facade")
        record = Log.assert_logged(
            "info",
            "captured",
            context={"test_case": "facade"},
        )
        assert record.message == "captured"
        assert Log.assert_logged("info", "captured") is record
        Log.assert_logged_times(1, "info", "captured")
        Log.assert_logged_times(1, "info", "captured")
        Log.assert_not_logged("error")
        Log.assert_not_logged("error")
        assert fake.driver.records == (record,)

    Log.flush()
    assert manager.get_channels()


def test_facade_rejects_assertions_outside_a_fake_scope() -> None:
    """Require a fake scope before using capture assertions.

    Calling an assertion without an active fake fails explicitly.
    """
    with pytest.raises(RuntimeError):
        Log.assert_nothing_logged()


@pytest.mark.anyio
async def test_log_fake_restores_the_container_manager_after_failure() -> None:
    """Restore the application manager when fake usage raises.

    The fake owns its temporary manager and leaves the original service
    available for later resolutions.
    """
    application = Application(
        settings=ApplicationSettings(
            logging={"channels": {"default": {"driver": "memory"}}}
        ),
        providers=(LoggingServiceProvider(),),
    )
    failure = "fake scope failed"

    async with application:
        original = Log.manager()

        def fail_in_fake() -> None:
            """Raise after resolving the temporary fake manager.

            The outer scope verifies that the original manager is restored.
            """
            with Log.fake():
                assert Log.manager() is not original
                raise RuntimeError(failure)

        with pytest.raises(RuntimeError, match=failure):
            fail_in_fake()

        assert Log.manager() is original


@pytest.mark.anyio
async def test_facade_async_flush_and_close_methods_are_available() -> None:
    """Expose explicit asynchronous lifecycle and exception operations.

    Callers await completion instead of relying on unmanaged tasks.
    """
    application = Application(
        settings=ApplicationSettings(
            logging={"channels": {"default": {"driver": "memory"}}}
        ),
        providers=(LoggingServiceProvider(),),
    )

    async with application:
        manager = await application.make(LogManager)
        await Log.log_async("info", "async record")
        await Log.exception_async(
            "async exception record",
            exception=ValueError(_EXCEPTION_MESSAGE),
        )
        await Log.flush_async()
        await Log.close_async()
        with pytest.raises(RuntimeError):
            manager.channel()
