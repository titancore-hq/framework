"""Register Validation through the native Dishka application graph.

The provider resolves settings from the canonical Config repository.
"""

from titanspan.container import Provider, Scope, provide
from titanspan.contracts.config import ConfigRepository
from titanspan.contracts.validation import ValidationService
from titanspan.validation.configuration import ValidationConfiguration
from titanspan.validation.validator import Validator


class ValidationServiceProvider(Provider):
    """Compose one configured validator and expose its public contract.

    Dishka caches both provider products in the application scope.
    """

    @provide(scope=Scope.APP)
    def validator(self, repository: ConfigRepository) -> Validator:
        """Build a validator from application-owned configuration.

        Args:
            repository: Canonical configuration repository.

        Returns:
            Stateless Pydantic adapter with application defaults.
        """
        return Validator(
            ValidationConfiguration.from_repository(repository),
        )

    @provide(scope=Scope.APP)
    def validation_service(
        self,
        validator: Validator,
    ) -> ValidationService:
        """Expose the same implementation under its contract.

        Args:
            validator: Application-owned concrete service.

        Returns:
            The validator under the stable Validation protocol.
        """
        return validator


__all__ = ["ValidationServiceProvider"]
