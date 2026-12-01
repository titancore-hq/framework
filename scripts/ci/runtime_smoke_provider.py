"""Define the provider used by the installed-package smoke check.

The provider verifies the installed dependency integration.
"""

from titanspan.config import Repository as ConfigRepository
from titanspan.dependencies import Provider, Scope, provide

if __package__:
    from scripts.ci.runtime_smoke_service import SmokeService
else:
    from runtime_smoke_service import SmokeService


class SmokeProvider(Provider):
    """Provide a service through the installed integration.

    This verifies that applications can register native providers.
    """

    @provide(scope=Scope.APP)
    def service(self, config: ConfigRepository) -> SmokeService:
        """Build the smoke service from injected configuration.

        Args:
            config: Configuration registered by the application.

        Returns:
            The application-scoped smoke service.
        """
        return SmokeService(config.string("app.name"))


__all__ = ["SmokeProvider"]
