"""Expose scoped developer conveniences.

Applications select these integrations when registering providers.
"""

from titanspan.facades.http import Http

__all__ = ["Http"]
