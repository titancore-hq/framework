"""Build nested route groups with inherited metadata.

The builder keeps group state local to one router declaration.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from titancore.routing.metadata import join_name, join_path

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from titancore.contracts.routing import RouterGroupContext
    from titancore.contracts.routing.types import RouteMiddleware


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
        self._prefix = join_path(self._prefix, "/" + value.strip("/")).rstrip(
            "/"
        )
        return self

    def name(self, value: str) -> RouteGroupBuilder:
        """Add a name prefix to this group.

        Args:
            value: Prefix such as ``admin`` or ``admin.``.

        Returns:
            This builder for fluent composition.
        """
        if value:
            self._name_prefix = (
                join_name(self._name_prefix, value).rstrip(".") + "."
            )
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


__all__ = ["RouteGroupBuilder"]
