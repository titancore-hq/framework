"""Build one native Application from explicit bootstrap configuration.

The builder only collects inputs. Application remains the sole composition
root and owns every registered service and lifecycle resource.
"""

from __future__ import annotations

from importlib.metadata import EntryPoint, entry_points
from inspect import isclass
from typing import TYPE_CHECKING, Self, cast

from starlette.middleware import Middleware

from titanspan.contracts.foundation import ServiceProvider
from titanspan.foundation.exceptions import ProviderDiscoveryError

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence
    from pathlib import Path

    from titanspan.config import Settings
    from titanspan.contracts.foundation.lifecycle import (
        ApplicationExceptionHandler,
        ApplicationLifecycleCallback,
    )
    from titanspan.contracts.http import HttpMiddleware, MiddlewareItem
    from titanspan.foundation.application import Application
    from titanspan.logging import LogCustomizer, LoggingConfiguration
    from titanspan.logging.logger import Logger
    from titanspan.routing.router import Router

from titanspan.http.middleware import (
    MaintenanceModeMiddleware,
    PathEncodingMiddleware,
    RequestSizeLimitMiddleware,
    SecurityHeadersMiddleware,
    TrustedProxyMiddleware,
)

_DEFAULT_PROVIDER_GROUP = "titanspan.providers"
_INVALID_PROVIDER_ERROR = "entry point did not provide a ServiceProvider"
_HTTP_MIDDLEWARE_INSERTION_REFERENCE_ERROR = (
    "HTTP middleware insertion reference is not configured."
)
_HTTP_SECURITY_MIDDLEWARE_OUTERMOST_ERROR = (
    "Security header middleware must remain outermost."
)


class ApplicationBuilder:
    """Collect trusted application options before creating an Application.

    Provider entry points are loaded only when requested. The builder never
    scans application modules or constructs a second service registry.
    """

    def __init__(self, application_type: type[Application]) -> None:
        """Create a builder for the selected application class.

        Args:
            application_type: Application implementation constructed by
                :meth:`build`.
        """
        self._application_type = application_type
        self._base_path: str | Path | None = None
        self._config: dict[str, object] | None = None
        self._settings: Settings | None = None
        self._providers: list[ServiceProvider] = []
        self._external_providers: list[object] = []
        # Canonical applications receive conservative response headers.
        self._middleware: list[type[HttpMiddleware]] = [
            SecurityHeadersMiddleware,
            MaintenanceModeMiddleware,
            RequestSizeLimitMiddleware,
        ]
        self._asgi_middleware: list[Middleware] = []
        self._route_middleware_aliases: list[
            tuple[str, type[HttpMiddleware]]
        ] = []
        self._route_middleware_groups: list[
            tuple[str, tuple[MiddlewareItem, ...]]
        ] = []
        self._route_middleware_configurations: list[
            Callable[[Router], None]
        ] = []
        self._logging: LoggingConfiguration | Mapping[str, object] | None = None
        self._logging_customizers: dict[str, LogCustomizer[Logger]] = {}
        self._startup_callbacks: list[ApplicationLifecycleCallback] = []
        self._shutdown_callbacks: list[ApplicationLifecycleCallback] = []
        self._exception_handlers: dict[
            type[Exception], ApplicationExceptionHandler
        ] = {}
        self._discovered_entries: set[tuple[str, str]] = set()

    def with_base_path(self, path: str | Path) -> Self:
        """Set the trusted root used by configuration and path helpers.

        Args:
            path: Application root directory.

        Returns:
            This builder for chained configuration.
        """
        self._base_path = path
        return self

    def with_config(self, values: Mapping[str, object]) -> Self:
        """Set final configuration overrides for the built Application.

        A later call replaces the previous override mapping. This mirrors
        explicit application construction and avoids hidden merge rules.

        Args:
            values: Values applied after trusted configuration sources.

        Returns:
            This builder for chained configuration.
        """
        self._config = dict(values)
        return self

    def with_settings(self, settings: Settings) -> Self:
        """Set the typed settings object used during bootstrap.

        Args:
            settings: Validated Titanspan settings for this application.

        Returns:
            This builder for chained configuration.
        """
        self._settings = settings
        return self

    def with_service_provider(self, provider: ServiceProvider) -> Self:
        """Register one native provider after framework providers.

        Args:
            provider: Provider that contributes native services.

        Returns:
            This builder for chained configuration.
        """
        self._providers.append(provider)
        return self

    def discover_providers(
        self,
        *,
        group: str = _DEFAULT_PROVIDER_GROUP,
    ) -> Self:
        """Load installed providers from one explicitly selected group.

        Installed distributions are trusted application code. Entry points
        are ordered by name and value before they are loaded.

        Args:
            group: Python entry-point group to inspect.

        Returns:
            This builder with discovered providers appended.

        Raises:
            ProviderDiscoveryError: If an entry point fails to load or does
                not provide a provider instance or zero-argument class.
        """
        entries = sorted(
            entry_points(group=group),
            key=lambda item: (item.name, item.value),
        )
        for entry in entries:
            identity = (group, entry.value)
            if identity in self._discovered_entries:
                continue
            self._providers.append(_load_provider(entry))
            self._discovered_entries.add(identity)
        return self

    def with_fastapi_provider(self, provider: object) -> Self:
        """Add one explicit third-party FastAPI interoperability provider.

        Args:
            provider: Backend provider accepted by the private adapter.

        Returns:
            This builder for chained configuration.
        """
        self._external_providers.append(provider)
        return self

    def with_http_middleware(
        self,
        *middleware: type[HttpMiddleware],
    ) -> Self:
        """Append ordered application-wide native HTTP middleware.

        Args:
            *middleware: Middleware classes in outer-to-inner order.

        Returns:
            This builder for chained configuration.
        """
        self._middleware.extend(middleware)
        return self

    def with_route_middleware_alias(
        self,
        alias: str,
        middleware: type[HttpMiddleware],
    ) -> Self:
        """Register one route middleware alias on the built Router.

        Args:
            alias: Stable name used by route and group declarations.
            middleware: Middleware type resolved by the application Container.

        Returns:
            This builder for chained configuration.
        """
        self._route_middleware_aliases.append((alias, middleware))
        return self

    def with_route_middleware_group(
        self,
        name: str,
        middleware: Sequence[MiddlewareItem],
    ) -> Self:
        """Register one route middleware group on the built Router.

        Args:
            name: Group name referenced by route declarations.
            middleware: Declarations stored in their execution order.

        Returns:
            This builder for chained configuration.
        """
        self._route_middleware_groups.append((name, tuple(middleware)))
        return self

    def configure_route_middleware(
        self,
        configure: Callable[[Router], None],
    ) -> Self:
        """Configure route middleware on each built Application's Router.

        The callback runs after aliases and groups have been registered and
        before application startup freezes route configuration.

        Args:
            configure: Trusted callback using the native Router configuration.

        Returns:
            This builder for chained configuration.
        """
        self._route_middleware_configurations.append(configure)
        return self

    def with_asgi_middleware(self, middleware: Middleware) -> Self:
        """Register ASGI middleware through Starlette's public descriptor.

        Middleware is applied in registration order, outermost first. Starlette
        owns construction and request handling for these backend components.

        Args:
            middleware: Starlette middleware class and constructor options.

        Returns:
            This builder for chained configuration.
        """
        self._asgi_middleware.append(
            Middleware(
                middleware.cls,
                *middleware.args,
                **middleware.kwargs,
            ),
        )
        return self

    def prepend_http_middleware(
        self,
        *middleware: type[HttpMiddleware],
    ) -> Self:
        """Prepend application middleware without moving security defaults.

        Args:
            *middleware: Classes inserted before existing application classes.

        Returns:
            This builder for chained configuration.
        """
        index = (
            1
            if self._middleware
            and self._middleware[0] is SecurityHeadersMiddleware
            else 0
        )
        self._middleware[index:index] = middleware
        return self

    def insert_http_middleware_before(
        self,
        reference: type[HttpMiddleware],
        *middleware: type[HttpMiddleware],
    ) -> Self:
        """Insert middleware before the first matching class.

        Args:
            reference: Existing class used as the insertion anchor.
            *middleware: Classes inserted in their declared order.

        Returns:
            This builder for chained configuration.

        Raises:
            ValueError: If the reference is missing or is the outer security
                boundary.
        """
        if (
            reference is SecurityHeadersMiddleware
            and reference in self._middleware
        ):
            raise ValueError(_HTTP_SECURITY_MIDDLEWARE_OUTERMOST_ERROR)
        self._insert_http_middleware(reference, middleware, after=False)
        return self

    def insert_http_middleware_after(
        self,
        reference: type[HttpMiddleware],
        *middleware: type[HttpMiddleware],
    ) -> Self:
        """Insert global middleware after the first matching class.

        Args:
            reference: Existing class used as the insertion anchor.
            *middleware: Classes inserted in their declared order.

        Returns:
            This builder for chained configuration.

        Raises:
            ValueError: If the reference is not in the current stack.
        """
        self._insert_http_middleware(reference, middleware, after=True)
        return self

    def remove_http_middleware(
        self,
        *middleware: type[HttpMiddleware],
    ) -> Self:
        """Remove every matching middleware class from the global stack.

        Args:
            *middleware: Middleware classes excluded from this application.

        Returns:
            This builder for chained configuration.
        """
        excluded = set(middleware)
        self._middleware = [
            item for item in self._middleware if item not in excluded
        ]
        return self

    def replace_http_middleware(
        self,
        original: type[HttpMiddleware],
        replacement: type[HttpMiddleware],
    ) -> Self:
        """Replace each matching class while preserving stack positions.

        Args:
            original: Middleware class selected for replacement.
            replacement: Middleware class inserted at matching positions.

        Returns:
            This builder for chained configuration.
        """
        self._middleware = [
            replacement if item is original else item
            for item in self._middleware
        ]
        return self

    def _insert_http_middleware(
        self,
        reference: type[HttpMiddleware],
        middleware: tuple[type[HttpMiddleware], ...],
        *,
        after: bool,
    ) -> None:
        """Insert classes at the first matching global stack position.

        Args:
            reference: Existing class used as the insertion anchor.
            middleware: Ordered classes inserted at that position.
            after: Whether insertion follows the anchor.

        Raises:
            ValueError: If the reference is not in the current stack.
        """
        try:
            index = self._middleware.index(reference)
        except ValueError as error:
            raise ValueError(
                _HTTP_MIDDLEWARE_INSERTION_REFERENCE_ERROR,
            ) from error
        if after:
            index += 1
        self._middleware[index:index] = middleware

    def with_logging(
        self,
        configuration: LoggingConfiguration | Mapping[str, object],
    ) -> Self:
        """Set an explicit logging configuration override.

        Args:
            configuration: Native logging settings or a validated mapping.

        Returns:
            This builder for chained configuration.
        """
        self._logging = configuration
        return self

    def with_logging_customizer(
        self,
        name: str,
        customizer: LogCustomizer[Logger],
    ) -> Self:
        """Register a native logger customizer by its configured name.

        Args:
            name: Customizer name referenced by a channel configuration.
            customizer: Callback that configures one native logger.

        Returns:
            This builder for chained configuration.
        """
        self._logging_customizers[name] = customizer
        return self

    def on_startup(
        self,
        callback: ApplicationLifecycleCallback,
    ) -> Self:
        """Append a callback that runs after provider boot.

        Args:
            callback: Zero-argument synchronous or asynchronous callback.

        Returns:
            This builder for chained configuration.
        """
        self._startup_callbacks.append(callback)
        return self

    def on_shutdown(
        self,
        callback: ApplicationLifecycleCallback,
    ) -> Self:
        """Append a callback that runs before resource cleanup.

        Shutdown callbacks run in reverse registration order.

        Args:
            callback: Zero-argument synchronous or asynchronous callback.

        Returns:
            This builder for chained configuration.
        """
        self._shutdown_callbacks.append(callback)
        return self

    def with_exception_handler(
        self,
        exception_type: type[Exception],
        handler: ApplicationExceptionHandler,
    ) -> Self:
        """Register a native exception renderer for the built application.

        Args:
            exception_type: Exception class selected by the ASGI adapter.
            handler: Callable using native request and response contracts.

        Returns:
            This builder for chained configuration.
        """
        self._exception_handlers[exception_type] = handler
        return self

    def build(self) -> Application:
        """Construct the application through its canonical composition root.

        Returns:
            A fully configured, not-yet-started application.
        """
        application = self._application_type(
            base_path=self._base_path,
            config=self._config,
            settings=self._settings,
            service_providers=tuple(self._providers),
            providers=tuple(self._external_providers),
            logging=self._logging,
            logging_customizers=self._logging_customizers,
            http_middleware=tuple(self._middleware),
            startup_callbacks=tuple(self._startup_callbacks),
            shutdown_callbacks=tuple(self._shutdown_callbacks),
            exception_handlers=self._exception_handlers,
        )
        for alias, middleware in self._route_middleware_aliases:
            application.router.alias_middleware(alias, middleware)
        for name, middleware in self._route_middleware_groups:
            application.router.middleware_group(name, middleware)
        for configure in self._route_middleware_configurations:
            configure(application.router)
        for middleware in reversed(self._asgi_middleware):
            application.asgi.add_middleware(
                middleware.cls,
                *middleware.args,
                **middleware.kwargs,
            )
        server = application.http_configuration.server
        security_headers = (
            server.security_headers
            if SecurityHeadersMiddleware in self._middleware
            else ()
        )
        if server.trusted_proxies:
            application.asgi.add_middleware(
                TrustedProxyMiddleware,
                trusted_proxies=server.trusted_proxies,
                trusted_headers=server.trusted_proxy_headers,
            )
        application.asgi.add_middleware(
            PathEncodingMiddleware,
            security_headers=security_headers,
        )
        return application

    _application_type: type[Application]
    _base_path: str | Path | None
    _config: dict[str, object] | None
    _settings: Settings | None
    _providers: list[ServiceProvider]
    _external_providers: list[object]
    _middleware: list[type[HttpMiddleware]]
    _asgi_middleware: list[Middleware]
    _route_middleware_aliases: list[tuple[str, type[HttpMiddleware]]]
    _route_middleware_groups: list[tuple[str, tuple[MiddlewareItem, ...]]]
    _route_middleware_configurations: list[Callable[[Router], None]]
    _logging: LoggingConfiguration | Mapping[str, object] | None
    _logging_customizers: dict[str, LogCustomizer[Logger]]
    _startup_callbacks: list[ApplicationLifecycleCallback]
    _shutdown_callbacks: list[ApplicationLifecycleCallback]
    _exception_handlers: dict[type[Exception], ApplicationExceptionHandler]
    _discovered_entries: set[tuple[str, str]]


def _load_provider(entry: EntryPoint) -> ServiceProvider:
    """Load and validate one explicitly selected provider entry point.

    Args:
        entry: Installed provider entry point.

    Returns:
        A zero-argument provider instance.

    Raises:
        ProviderDiscoveryError: If loading, construction, or validation
            fails.
    """
    try:
        candidate = entry.load()
        provider = (
            cast("Callable[[], object]", candidate)()
            if isclass(candidate)
            else candidate
        )
    except Exception as error:
        raise ProviderDiscoveryError(
            entry.name,
            type(error).__name__,
        ) from error
    if not isinstance(provider, ServiceProvider):
        raise ProviderDiscoveryError(entry.name, _INVALID_PROVIDER_ERROR)
    return provider


__all__ = ["ApplicationBuilder"]
