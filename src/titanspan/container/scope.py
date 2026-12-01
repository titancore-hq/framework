"""Define the resolver-neutral service lifetimes.

Applications select a lifetime without importing the delegated resolver.
"""

from enum import Enum


class Scope(str, Enum):
    """Name the service lifetimes supported by the container boundary.

    The provider adapter translates these values to the configured resolver.
    """

    APP = "app"
    REQUEST = "request"


__all__ = ["Scope"]
