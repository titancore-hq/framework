"""Abort request handling with expected HTTP failures.

The exception-handler bootstrapper renders raised failures through
the framework's structured error responses.
"""

from collections.abc import Mapping
from typing import NoReturn

from titancore.http.exceptions import HttpException


def abort(
    status_code: int = 404,
    message: str = "",
    *,
    headers: Mapping[str, str] | None = None,
) -> NoReturn:
    """Raise an expected HTTP failure immediately.

    Args:
        status_code: HTTP status code for the failure response.
        message: Failure detail rendered in the response.
        headers: Additional response headers for the failure.

    Raises:
        HttpException: Always, with the given status and detail.
    """
    raise HttpException(status_code, message, headers=headers)


def abort_if(
    condition: bool,
    status_code: int = 404,
    message: str = "",
    *,
    headers: Mapping[str, str] | None = None,
) -> None:
    """Raise an expected HTTP failure when a condition holds.

    Args:
        condition: Whether to abort request handling.
        status_code: HTTP status code for the failure response.
        message: Failure detail rendered in the response.
        headers: Additional response headers for the failure.

    Raises:
        HttpException: When ``condition`` is true.
    """
    if condition:
        abort(status_code, message, headers=headers)


def abort_unless(
    condition: bool,
    status_code: int = 404,
    message: str = "",
    *,
    headers: Mapping[str, str] | None = None,
) -> None:
    """Raise an expected HTTP failure unless a condition holds.

    Args:
        condition: Whether request handling may continue.
        status_code: HTTP status code for the failure response.
        message: Failure detail rendered in the response.
        headers: Additional response headers for the failure.

    Raises:
        HttpException: When ``condition`` is false.
    """
    if not condition:
        abort(status_code, message, headers=headers)


__all__ = ["abort", "abort_if", "abort_unless"]
