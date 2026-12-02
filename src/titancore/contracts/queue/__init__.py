"""Expose durable dispatch and result contracts.

Native broker declarations remain private to the queue module.
"""

from titancore.contracts.queue.manager import QueueManager
from titancore.contracts.queue.result import Result

__all__ = ["QueueManager", "Result"]
