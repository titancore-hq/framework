"""Define the internal contract required by route group builders.

The concrete router owns the context implementation; builders only need this
small boundary to remain independent from the router module.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Callable
    from contextlib import AbstractContextManager


@runtime_checkable
class RouterGroupContext(Protocol):
    """Define the context operation used by nested route declarations.

    This contract keeps the group builder free of a concrete-router import.
    """

    def group_context(
        self,
        prefix: str,
        name_prefix: str,
        middleware: tuple[Callable[..., object], ...],
    ) -> AbstractContextManager[None]:
        """Return a context for inherited route metadata.

        Args:
            prefix: Path prefix inherited by child routes.
            name_prefix: Name prefix inherited by child routes.
            middleware: Middleware inherited by child routes.

        Returns:
            A context manager for the nested declaration scope.
        """
        ...


__all__ = ["RouterGroupContext"]
