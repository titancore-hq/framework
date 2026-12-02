"""Provide a constructor with postponed dependency annotations.

Container calls must resolve the constructor's own annotation namespace.
"""

from __future__ import annotations

# Container invocation evaluates this postponed annotation at runtime.
from tests.unit.container.service import Service  # noqa: TC002


class ConstructorConsumer:
    """Retain a constructor-injected service.

    The postponed annotation resolves in this module.
    """

    def __init__(self, service: Service) -> None:
        """Retain the supplied service.

        Args:
            service: Container-owned dependency.
        """
        self.service = service


__all__ = ["ConstructorConsumer"]
