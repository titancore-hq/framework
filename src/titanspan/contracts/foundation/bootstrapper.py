"""Define the generic application bootstrapper contract.

Bootstrapper implementations prepare one application type before startup.
"""

from __future__ import annotations

from typing import Protocol, TypeVar

ApplicationT_contra = TypeVar("ApplicationT_contra", contravariant=True)


class Bootstrapper(Protocol[ApplicationT_contra]):
    """Define one application bootstrap operation.

    Bootstrapper instances may bind repositories or other context values.
    """

    def bootstrap(self, app: ApplicationT_contra) -> None:
        """Prepare the application before its service container starts.

        Args:
            app: Application receiving the bootstrap state.
        """
        ...


__all__ = ["Bootstrapper"]
