"""Verify reporting and rendering of application exceptions.

This declaration defines a documented Titancore boundary.
"""

import logging

import pytest

from titancore.foundation.exception_handler import ExceptionHandler
from titancore.logging import Logger

pytestmark = pytest.mark.unit


def test_exception_handler_reports_to_the_application_logger(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Report an exception through the configured application logger.

    This declaration defines a documented Titancore boundary.
    """
    handler = ExceptionHandler(Logger("exception-handler"))

    with caplog.at_level(logging.ERROR, logger="exception-handler"):
        handler.report(ValueError("broken"))

    assert len(caplog.records) == 1
    assert caplog.records[0].levelno == logging.ERROR
    assert "broken" in caplog.records[0].message


def test_console_rendering_is_side_effect_free(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Format console errors independently from exception reporting.

    This declaration defines a documented Titancore boundary.
    """
    handler = ExceptionHandler(Logger("render-handler"))

    assert handler.render_for_console(ValueError("console")) == (
        "ValueError: console"
    )
    assert not caplog.records
