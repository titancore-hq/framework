"""Expose configured AI models.

Applications select these integrations when registering providers.
"""

from titanspan.ai.service_provider import ModelProvider

__all__ = ["ModelProvider"]
