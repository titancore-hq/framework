"""Build nested route groups with inherited metadata.

The builder keeps group state local to one router declaration.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from titanspan.contracts.routing import RouterGroupContext
    from titanspan.routing.route import RouteMiddleware


class RouteGroupBuilder:
    """Accumulate prefix, name, and middleware values for one group.

    Calling ``group`` applies the accumulated values to nested declarations.
    """

    def __init__(self, router: RouterGroupContext) -> None:
        """Create a builder owned by one application router.

        Args:
            router: Router receiving declarations made inside the group.
        """
        self._router = router
        self._prefix = ""
        self._name_prefix = ""
        self._middleware: list[RouteMiddleware] = []

    def prefix(self, value: str) -> RouteGroupBuilder:
        """Add a path prefix to this group.

        Args:
            value: Relative or absolute path prefix.

        Returns:
            This builder for fluent composition.
        """
        self._prefix = _join_paths(self._prefix, value)
        return self

    def name(self, value: str) -> RouteGroupBuilder:
        """Add a name prefix to this group.

        Args:
            value: Prefix such as ``admin`` or ``admin.``.

        Returns:
            This builder for fluent composition.
        """
        self._name_prefix = _join_names(self._name_prefix, value)
        return self

    def middleware(
        self,
        value: RouteMiddleware | Sequence[RouteMiddleware],
    ) -> RouteGroupBuilder:
        """Append inherited middleware to this group.

        Args:
            value: One middleware callable or an ordered sequence.

        Returns:
            This builder for fluent composition.
        """
        values = (value,) if callable(value) else tuple(value)
        self._middleware.extend(values)
        return self

    def group(self, callback: Callable[[], object]) -> object:
        """Run a route declaration callback within this group.

        Args:
            callback: Function that declares routes and nested groups.

        Returns:
            The callback result.
        """
        with self._router.group_context(
            self._prefix,
            self._name_prefix,
            tuple(self._middleware),
        ):
            return callback()


def _join_paths(parent: str, child: str) -> str:
    """Join route prefixes while keeping one leading slash.

    Args:
        parent: Existing group prefix.
        child: Prefix being appended.

    Returns:
        A normalized combined prefix.
    """
    if not child:
        return parent

    normalized = f"/{child.strip('/')}"
    if normalized == "/":
        return parent

    return f"{parent}{normalized}" if parent else normalized


def _join_names(parent: str, child: str) -> str:
    """Join route-name prefixes with one separating period.

    Args:
        parent: Existing group name prefix.
        child: Prefix being appended.

    Returns:
        A normalized name prefix.
    """
    if not child:
        return parent

    if not parent:
        return child.rstrip(".") + "."

    return parent.rstrip(".") + "." + child.strip(".") + "."


__all__ = ["RouteGroupBuilder"]
