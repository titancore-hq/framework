"""Verify reporting and rendering of application exceptions.

This declaration defines a documented Titanspan boundary.
"""

import logging

import pytest
from fastapi import HTTPException

from titanspan.foundation.exception_handler import ExceptionHandler
from titanspan.logging import Logger

pytestmark = pytest.mark.unit


def test_exception_handler_reports_to_the_application_logger(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Report an exception through the configured application logger.

    This declaration defines a documented Titanspan boundary.
    """
    handler = ExceptionHandler(Logger("exception-handler"))

    with caplog.at_level(logging.ERROR, logger="exception-handler"):
        handler.report(ValueError("broken"))

    assert len(caplog.records) == 1
    assert caplog.records[0].levelno == logging.ERROR
    assert "broken" in caplog.records[0].message


def test_exception_handler_renders_http_and_internal_errors() -> None:
    """Keep HTTP details while hiding unexpected internal details.

    This declaration defines a documented Titanspan boundary.
    """
    handler = ExceptionHandler(Logger("render-handler"))

    assert handler.render(HTTPException(404, "missing")) == (
        404,
        {"detail": "missing"},
    )
    assert handler.render(RuntimeError("secret")) == (
        500,
        {"detail": "Internal Server Error"},
    )
    assert handler.render_for_console(ValueError("console")) == (
        "ValueError: console"
    )
