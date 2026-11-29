"""Expose persistent AI memory.

Applications select these integrations when registering providers.
"""

from titanspan.ai.memory.service_provider import MemoryProvider

__all__ = ["MemoryProvider"]
