"""Compose the stateless validation factory through the public container.

Application schemas remain owned by the application.
"""

from __future__ import annotations

from titancore.container import Provider, Scope, provide
from titancore.contracts.validation import Factory as ValidationFactoryContract
from titancore.validation.factory import Factory


class ValidationServiceProvider(Provider):
    """Register one application validation factory.

    Each validation call still creates an independent outcome.
    """

    def __init__(self) -> None:
        """Expose the factory through its contract and service key.

        All aliases resolve through the existing container graph.
        """
        super().__init__()
        self.alias_service(Factory, ValidationFactoryContract)
        self.alias_service(Factory, "validator")

    @provide(scope=Scope.APP)
    def provide_factory(self) -> Factory:
        """Create the application-owned stateless factory.

        Returns:
            Validation factory delegating to Pydantic.
        """
        return Factory()


__all__ = ["ValidationServiceProvider"]
