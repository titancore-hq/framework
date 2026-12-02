"""Verify the small framework-shaped logger facade.

This declaration defines a documented Titancore boundary.
"""

import logging

import pytest

from titancore.logging import Logger

pytestmark = pytest.mark.unit
LOGGER_ERROR = "failed"


def _raise_logger_error() -> None:
    """Raise one test exception for logger exception handling.

    This declaration defines a documented Titancore boundary.
    """
    raise ValueError(LOGGER_ERROR)


def test_logger_writes_level_message_and_context(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Write a message with the context supplied by the caller.

    This declaration defines a documented Titancore boundary.
    """
    logger = Logger("test-logger")

    with caplog.at_level(logging.INFO, logger="test-logger"):
        logger.log("info", "request received", {"request_id": "abc"})

    assert len(caplog.records) == 1
    assert caplog.records[0].levelno == logging.INFO
    assert caplog.records[0].message == ("request received {request_id='abc'}")


def test_logger_context_can_be_shared_and_removed(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Preserve framework-style shared context on a logger instance.

    This declaration defines a documented Titancore boundary.
    """
    logger = Logger("context-logger").with_context({"app": "demo"})

    with caplog.at_level(logging.DEBUG, logger="context-logger"):
        logger.emergency("emergency")
        logger.alert("alert")
        logger.critical("critical")
        logger.error("error")
        logger.warning("warning")
        logger.notice("notice")
        logger.info("info")
        logger.debug("first")
        logger.without_context("app").debug("second")

    assert logger.name == "context-logger"
    assert logger.handlers == ()
    assert logger.get_context() == {}
    logger.flush_context()
    assert [record.message for record in caplog.records] == [
        "emergency {app='demo'}",
        "alert {app='demo'}",
        "critical {app='demo'}",
        "error {app='demo'}",
        "warning {app='demo'}",
        "notice {app='demo'}",
        "info {app='demo'}",
        "first {app='demo'}",
        "second",
    ]


def test_logger_accepts_numeric_levels_and_exception_context(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Accept native levels and preserve exception writes.

    This declaration defines a documented Titancore boundary.
    """
    logger = Logger("numeric-logger")

    with caplog.at_level(logging.DEBUG, logger="numeric-logger"):
        logger.log(logging.DEBUG, "numeric")
        try:
            _raise_logger_error()
        except ValueError:
            logger.exception("caught")

    assert [record.message for record in caplog.records] == [
        "numeric",
        "caught",
    ]
