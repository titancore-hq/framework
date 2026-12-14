"""Register framework service providers during application bootstrap.

The default sequence runs this bootstrapper after environment, configuration,
and logging loading. Providers are registered in one atomic container call so
cross-provider dependencies validate against the application graph. Providers
already registered by the application or a kernel register again harmlessly:
the resolver keeps the last registration for a service. The auth provider is
registered only when the application supplies a ``UserProvider``, because its
guard and gate factories depend on application-owned account retrieval.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from titancore.auth.service_provider import AuthServiceProvider
from titancore.contracts.auth.user_provider import UserProvider
from titancore.foundation.providers import PROVIDERS

if TYPE_CHECKING:
    from titancore.container import Provider
    from titancore.contracts import Application


class RegisterProviders:
    """Register all default framework providers with the application.

    Provider constructors take no dependencies; factories receive their
    services as injected parameters from the container graph.
    """

    def bootstrap(self, app: Application) -> None:
        """Register the default framework providers atomically.

        Args:
            app: Application receiving the framework providers.
        """
        providers: list[Provider] = [
            provider_type()
            for provider_type in PROVIDERS
            if provider_type is not AuthServiceProvider
            or app.bound(UserProvider)
        ]
        if providers:
            app.register(*providers)


__all__ = ["RegisterProviders"]
