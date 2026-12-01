"""Expose the application configuration repository.

The configuration bootstrapper supplies grouped values.
"""

from titanspan.support.mapping_repository import MappingRepository


class Repository(MappingRepository):
    """Store application configuration with dotted mapping access.

    The support repository owns lookup, mutation, and type checks.
    """


__all__ = ["Repository"]
