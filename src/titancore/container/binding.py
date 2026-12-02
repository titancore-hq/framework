"""Describe one public container registration.

The binding record keeps registration metadata separate from resolution.
"""

from __future__ import annotations

from dataclasses import dataclass

_MISSING = object()


@dataclass(frozen=True)
class Binding:
    """Store one concrete implementation and its sharing policy.

    An explicit instance is represented separately from a factory binding.
    """

    concrete: object
    shared: bool
    instance: object = _MISSING

    def has_instance(self) -> bool:
        """Determine whether an explicit instance was registered.

        Returns:
            Whether this record contains an instance rather than a factory.
        """
        return self.instance is not _MISSING


__all__ = ["Binding"]
