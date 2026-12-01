"""Expose the application lifecycle error at the foundation boundary.

Foundation callers retain one stable exception import.
"""

from titanspan.container.exceptions import ApplicationLifecycleError

__all__ = ["ApplicationLifecycleError"]
