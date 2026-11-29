"""Expose native document retrieval.

Applications select these integrations when registering providers.
"""

from titanspan.tools.retrieval.service_provider import RetrievalProvider

__all__ = ["RetrievalProvider"]
