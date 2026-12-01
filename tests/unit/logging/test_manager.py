"""Verify configured logging channels and framework-shaped manager methods.

This declaration defines a documented Titanspan boundary.
"""

import asyncio
import logging
from pathlib import Path

import pytest

from titanspan.logging import LogManager

pytestmark = pytest.mark.unit


def test_manager_builds_a_single_channel_from_configuration(
    tmp_path: Path,
) -> None:
    """Build a configured single channel beneath the application root.

    This declaration defines a documented Titanspan boundary.
    """
    manager = LogManager(
        tmp_path,
        {
            "default": "single",
            "channels": {
                "single": {
                    "driver": "single",
                    "path": "storage/logs/application.log",
                    "level": "info",
                }
            },
        },
    )

    manager.info("configured", {"job": "test"})
    manager.close()

    log_path = tmp_path / "storage" / "logs" / "application.log"
    assert log_path.read_text(encoding="utf-8").endswith(
        "configured {job='test'}\n"
    )


def test_manager_uses_stack_channels(tmp_path: Path) -> None:
    """Send one message to every channel in a configured stack.

    This declaration defines a documented Titanspan boundary.
    """
    manager = LogManager(
        tmp_path,
        {
            "default": "stack",
            "channels": {
                "stack": {
                    "driver": "stack",
                    "channels": ["single", "console"],
                },
                "single": {
                    "driver": "single",
                    "path": "storage/logs/stack.log",
                },
                "console": {"driver": "console"},
            },
        },
    )

    assert manager.channel() is manager.channel("stack")
    manager.info("stacked")
    manager.close()

    assert "stacked" in (tmp_path / "storage" / "logs" / "stack.log").read_text(
        encoding="utf-8"
    )


def test_manager_rejects_unknown_channels(tmp_path: Path) -> None:
    """Reject undefined channels instead of silently changing output.

    This declaration defines a documented Titanspan boundary.
    """
    manager = LogManager(tmp_path, {"channels": {}})

    with pytest.raises(ValueError, match="Log channel 'missing'"):
        manager.channel("missing")


def test_manager_exposes_driver_defaults_context_and_cleanup(
    tmp_path: Path,
) -> None:
    """Exercise manager aliases, context, custom drivers, and cleanup.

    This declaration defines a documented Titanspan boundary.
    """
    manager = LogManager(
        tmp_path,
        {
            "default": "console",
            "channels": {
                "console": {"driver": "console", "level": logging.INFO},
                "single": {"driver": "single", "path": "one.log"},
            },
        },
    )
    assert manager.configuration["default"] == "console"
    assert manager.get_default_channel() == "console"
    assert manager.set_default_channel("single") is manager
    assert manager.get_default_channel() == "single"
    manager.log("info", "generic")
    assert manager.with_context({"request": "one"}) is manager
    assert manager.get_context() == {"request": "one"}
    assert manager.without_context("request") is manager
    assert manager.flush_context() is manager

    manager.extend("custom", lambda _config: logging.StreamHandler())
    assert manager.build({"driver": "custom"}).name.startswith("on-demand-")
    assert manager.stack(("single",)).name.startswith("stack-")
    manager.flush()
    manager.close()
    manager.close()

    with pytest.raises(RuntimeError, match="manager is closed"):
        manager.channel()


@pytest.mark.anyio
async def test_manager_context_isolated_between_tasks(tmp_path: Path) -> None:
    """Keep request values local even when tasks share a cached logger.

    A child inherits existing values and can replace them independently.
    """
    manager = LogManager(tmp_path)
    with_context = manager.with_context({"request": "parent"})
    logger = with_context.channel()

    async def child() -> dict[str, object]:
        """Change context inside a child task.

        The cached logger observes values from the current task.
        """
        manager.with_context({"request": "child"})
        return logger.get_context()

    try:
        assert await asyncio.create_task(child()) == {"request": "child"}
        assert logger.get_context() == {"request": "parent"}
    finally:
        manager.close()


def test_manager_rejects_invalid_configuration(tmp_path: Path) -> None:
    """Reject invalid stack, driver, level, and channel definitions.

    This declaration defines a documented Titanspan boundary.
    """
    with pytest.raises(TypeError, match="map"):
        LogManager(tmp_path, {"channels": {"bad": "value"}})

    invalid_stack = LogManager(
        tmp_path,
        {
            "default": "stack",
            "channels": {"stack": {"driver": "stack", "channels": "one"}},
        },
    )
    with pytest.raises(TypeError, match="iterable"):
        invalid_stack.channel()

    invalid_name = LogManager(
        tmp_path,
        {
            "default": "stack",
            "channels": {"stack": {"driver": "stack", "channels": [1]}},
        },
    )
    with pytest.raises(TypeError, match="strings"):
        invalid_name.channel()

    unsupported = LogManager(
        tmp_path,
        {"channels": {"bad": {"driver": "unknown"}}},
    )
    with pytest.raises(ValueError, match="not supported"):
        unsupported.channel("bad")

    invalid_level = LogManager(
        tmp_path,
        {"channels": {"bad": {"driver": "console", "level": []}}},
    )
    with pytest.raises(TypeError, match="levels"):
        invalid_level.channel("bad")

    default_channels = LogManager(tmp_path, {"channels": None})
    assert default_channels.channel().name == "console"


def test_manager_rejects_cycles_and_unknown_dynamic_methods(
    tmp_path: Path,
) -> None:
    """Detect stack cycles and preserve normal attribute errors.

    This declaration defines a documented Titanspan boundary.
    """
    manager = LogManager(
        tmp_path,
        {
            "default": "first",
            "channels": {
                "first": {"driver": "stack", "channels": ["second"]},
                "second": {"driver": "stack", "channels": ["first"]},
            },
        },
    )
    with pytest.raises(ValueError, match="cycle"):
        manager.channel()
    with pytest.raises(AttributeError, match="missing"):
        _ = manager.missing
