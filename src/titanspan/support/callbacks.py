"""Normalize callback results at synchronous and asynchronous boundaries.

Support utilities share coroutine cleanup and cancellation behavior.
"""

import inspect
from typing import TYPE_CHECKING, cast

from titanspan.support.exceptions import AsyncCallbackUsageError

if TYPE_CHECKING:
    from collections.abc import Awaitable


def reject_awaitable(
    result: object,
    source: str,
    async_api: str = "an explicit async API",
) -> None:
    """Reject an asynchronous result passed to a synchronous API.

    Args:
        result: Callback result.
        source: Name used in the diagnostic.
        async_api: Suggested asynchronous counterpart.
    """
    if inspect.isawaitable(result):
        if inspect.iscoroutine(result):
            result.close()
        raise AsyncCallbackUsageError(source, async_api)


async def resolve_awaitable(result: object) -> object:
    """Await a result only when the callback returned an awaitable.

    Args:
        result: Direct callback value or awaitable.

    Returns:
        Resolved callback value.
    """
    if inspect.isawaitable(result):
        return await cast("Awaitable[object]", result)
    return result


__all__ = ["reject_awaitable", "resolve_awaitable"]
