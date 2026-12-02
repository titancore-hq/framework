"""Provide an annotated callable object for container invocation.

The callback's method owns its postponed annotations.
"""

from __future__ import annotations

# Container invocation evaluates this postponed annotation at runtime.
from tests.unit.container.service import Service  # noqa: TC002


class CallableConsumer:
    """Return a dependency supplied to an instance call.

    Constructor state is independent from invocation dependencies.
    """

    def __call__(self, service: Service) -> Service:
        """Return the injected service.

        Args:
            service: Container-owned dependency.

        Returns:
            The exact dependency passed to this invocation.
        """
        return service


__all__ = ["CallableConsumer"]
