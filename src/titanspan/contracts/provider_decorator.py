"""Define the provider decorator contract.

The dependency adapter uses this protocol without copying its implementation.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import ParamSpec, TypeVar

    P = ParamSpec("P")
    T = TypeVar("T")


class ProviderDecorator(Protocol):
    """Describe a typed provider decorator returned by an adapter.

    The concrete dependency descriptor remains owned by the integration.
    """

    def __call__(
        self,
        source: Callable[P, T],
        /,
    ) -> object:
        """Convert a typed provider method into a descriptor.

        Args:
            source: Provider method analyzed during container creation.

        Returns:
            The integration-owned dependency descriptor.
        """
        ...


__all__ = ["ProviderDecorator"]
