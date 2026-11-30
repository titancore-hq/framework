"""Type callable factories accepted by framework service registrations.

Native resource providers use Dishka when they need managed generators.
"""

from collections.abc import Callable

type ServiceFactory[ServiceT] = Callable[..., ServiceT]
type ServiceExtension[ServiceT] = Callable[[ServiceT], ServiceT]

__all__ = ["ServiceExtension", "ServiceFactory"]
