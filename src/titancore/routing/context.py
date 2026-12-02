"""Manage the router context used by the route facade.

The context is separate from the facade so routing internals do not depend on
the public facade package.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from collections.abc import Generator

    from titancore.routing.router import Router

_ACTIVE_ROUTER: ContextVar[object | None] = ContextVar(
    "titancore_active_router",
    default=None,
)


@contextmanager
def router_context(router: Router) -> Generator[None, None, None]:
    """Activate one router while an application route module is evaluated.

    Args:
        router: Router receiving declarations made in the context.

    Yields:
        Control to the route module.
    """
    token = _ACTIVE_ROUTER.set(router)

    try:
        yield
    finally:
        _ACTIVE_ROUTER.reset(token)


def current_router() -> Router | None:
    """Return the router active for the current route module.

    Returns:
        The active router, or ``None`` outside route discovery.
    """
    router = _ACTIVE_ROUTER.get()
    if router is None:
        return None

    return cast("Router", router)


__all__ = ["current_router", "router_context"]
