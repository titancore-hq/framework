"""Verify framework-shaped facade delegation and lifecycle methods.

This declaration defines a documented Titancore boundary.
"""

import logging
from collections.abc import Iterator
from pathlib import Path

import pytest

from titancore.facades import App, Log
from titancore.logging import LogManager

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def standalone_facade_owner() -> Iterator[None]:
    """Keep standalone facade tests independent of ambient applications.

    Yields:
        Control with no selected application, restoring its previous owner.
    """
    previous = App.current_application()
    App.set_application(None)
    try:
        yield
    finally:
        App.set_application(previous)


def test_log_facade_delegates_channels_context_and_levels(
    tmp_path: Path,
) -> None:
    """Expose manager operations through the static ``Log`` facade.

    This declaration defines a documented Titancore boundary.
    """
    manager = LogManager(
        tmp_path,
        {
            "default": "single",
            "channels": {
                "single": {
                    "driver": "single",
                    "path": "storage/logs/facade.log",
                },
                "console": {"driver": "console"},
            },
        },
    )
    Log.set_manager(manager)

    try:
        assert Log.manager() is manager
        assert Log.channel() is Log.channel("single")
        assert Log.stack(("single",), "facade-stack").name == ("facade-stack")
        assert Log.build({"driver": "console"}).name.startswith("on-demand-")
        Log.extend("custom", lambda _config: logging.StreamHandler())
        assert Log.build({"driver": "custom"}).name.startswith("on-demand-")
        assert Log.with_context({"scope": "test"}) is manager
        assert Log.get_context() == {"scope": "test"}
        assert Log.without_context("scope") is manager
        assert Log.flush_context() is manager
        Log.log("info", "generic")
        Log.emergency("emergency")
        Log.alert("alert")
        Log.critical("critical")
        Log.error("error")
        Log.warning("warning")
        Log.notice("notice")
        Log.info("info")
        Log.debug("debug")
        Log.exception("exception")
        Log.flush()
    finally:
        Log.close()
        Log.set_manager(None)


def test_log_facade_creates_a_console_fallback() -> None:
    """Keep facade calls usable before application bootstrap.

    This declaration defines a documented Titancore boundary.
    """
    Log.set_manager(None)

    fallback = Log.manager()

    assert isinstance(fallback, LogManager)
    fallback.close()
    Log.set_manager(None)
