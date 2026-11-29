"""Expose native background job submission.

Applications select these integrations when registering providers.
"""

from titanspan.queue.service_provider import QueueProvider

__all__ = ["QueueProvider"]
