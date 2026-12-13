"""Register framework service providers during application bootstrap.

The default sequence runs this bootstrapper after environment, configuration,
and logging loading. Providers are registered in one atomic container call so
cross-provider dependencies validate against the application graph. Providers
the application or a kernel has already registered — for example through
``Application.with_providers`` — are skipped. The auth provider is registered
only when the application supplies a ``UserProvider``, because its guard and
gate factories depend on application-owned account retrieval.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from titancore.auth.service_provider import AuthServiceProvider
from titancore.contracts.auth.user_provider import UserProvider
from titancore.foundation.providers import PROVIDERS

if TYPE_CHECKING:
    from titancore.container import Provider
    from titancore.contracts import Application
    from titancore.foundation.application import (
        Application as FoundationApplication,
    )


class RegisterProviders:
    """Register all default framework providers with the application.

    Provider constructors take no dependencies; factories receive their
    services as injected parameters from the container graph.
    """

    def bootstrap(self, app: Application) -> None:
        """Register default providers that are not already registered.

        Args:
            app: Application receiving the framework providers.
        """
        impl = cast("FoundationApplication", app)
        found = impl._provider_registered  # type: ignore  # noqa: SLF001
        providers: list[Provider] = []
        for provider_type in PROVIDERS:
            if found(provider_type):
                continue
            if provider_type is AuthServiceProvider and not app.bound(
                UserProvider
            ):
                continue
            providers.append(provider_type())
        if providers:
            app.register(*providers)


__all__ = ["RegisterProviders"]
