"""Compose application settings and providers over FastAPI and Dishka.

Foundation owns application paths and startup hooks.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import TYPE_CHECKING

from dishka import Provider, Scope
from dishka.integrations.fastapi import FastapiProvider
from dishka.provider import BaseProvider
from fastapi import FastAPI

from titanspan._application_context import activate
from titanspan.config import ConfigManager, ConfigServiceProvider, Settings
from titanspan.config.application import ApplicationSettings
from titanspan.container import Container
from titanspan.container.injection import RequestScopeMiddleware
from titanspan.contracts.foundation import ApplicationPaths
from titanspan.foundation.exceptions import ApplicationLifecycleError
from titanspan.validation import install_validation_handlers

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator

    from dishka import AsyncContainer

    from titanspan.contracts.config import ConfigRepository
    from titanspan.foundation.service_provider import ServiceProvider


class Application(Container):
    """Own application paths, provider hooks, and the FastAPI lifespan.

    The base container composes and owns the single native Dishka graph.
    """

    _lifecycle_error = ApplicationLifecycleError

    def __init__(
        self,
        base_path: str | Path | None = None,
        *,
        providers: tuple[
            BaseProvider | ServiceProvider | type[ServiceProvider], ...
        ] = (),
        settings: Settings | None = None,
        config_repository: ConfigRepository | None = None,
    ) -> None:
        """Create the host and collect native and framework provider sources.

        Args:
            base_path: Trusted root. Defaults to the working directory.
            providers: Native provider instances or provider classes.
            settings: Validated application settings exposed in the app scope.
            config_repository: Optional canonical repository for this app.
        """
        root = Path.cwd() if base_path is None else Path(base_path)
        self._base_path = root.expanduser().resolve()
        selected_settings = settings
        if selected_settings is None and config_repository is None:
            selected_settings = ApplicationSettings.from_environment(
                env_file=self._base_path / ".env"
            )
        if config_repository is None:
            config_manager = ConfigManager(
                self._base_path,
                settings=selected_settings,
            )
            repository = config_manager.load(use_cache=False)
        else:
            repository = config_repository
        native = [
            value for value in providers if isinstance(value, BaseProvider)
        ]
        native.append(ConfigServiceProvider(repository))
        context: dict[object, object] = {}
        context[ApplicationPaths] = self
        if selected_settings is not None:
            settings_type = type(selected_settings)
            settings_provider = Provider()
            settings_provider.from_context(
                provides=settings_type, scope=Scope.APP
            )
            if settings_type is not Settings:
                settings_provider.alias(settings_type, provides=Settings)
            native.append(settings_provider)
            context[settings_type] = selected_settings
        super().__init__(
            providers=(*native, FastapiProvider()),
            context=context,
        )

        self._asgi = FastAPI(lifespan=self._lifespan)
        install_validation_handlers(self._asgi)
        self._asgi.add_middleware(
            RequestScopeMiddleware,
            root=lambda: self.native,
            container=self,
        )
        self._application_providers = tuple(
            value(self) if isinstance(value, type) else value.bind(self)
            for value in providers
            if not isinstance(value, BaseProvider)
        )
        self._started_application_providers: list[ServiceProvider] = []

    @property
    def asgi(self) -> FastAPI:
        """Return the FastAPI application for route and host registration.

        Returns:
            The application configured with native Dishka middleware.
        """
        return self._asgi

    @property
    def base_path(self) -> Path:
        """Return the resolved application root.

        Returns:
            The base directory selected during construction.
        """
        return self._base_path

    @property
    def services(self) -> AsyncContainer:
        """Return the started native container for advanced integrations.

        Returns:
            The native Dishka application container.
        """
        return self.native

    def path(self, *parts: str) -> Path:
        """Join trusted path segments beneath the application root.

        Args:
            *parts: Trusted relative path segments.

        Returns:
            The joined path. External input requires separate validation.
        """
        return self._base_path.joinpath(*parts)

    async def startup(self) -> None:
        """Register providers, validate the native graph, and boot services.

        A boot failure finalizes resources already opened through Dishka.
        """
        self._check_registration()
        try:
            for provider in self._application_providers:
                provider.register()
            await super().startup()
            self._asgi.state.dishka_container = self.native
            with activate(self._application_scope()):
                for provider in self._application_providers:
                    self._started_application_providers.append(provider)
                    await provider.boot()
        except BaseException as exc:
            await self._close(exc)
            raise

    async def shutdown(self) -> None:
        """Close the application through its native container.

        Repeated shutdown calls are safe.
        """
        await self.close()

    async def _close(self, exception: BaseException | None) -> None:
        """Shut down bound providers before Dishka releases app services.

        Args:
            exception: Active application failure passed to native cleanup.
        """
        if self._closed:
            return

        failures: list[BaseException] = []
        if self._root is not None:
            scope = self._application_scope()
            with activate(scope):
                for provider in reversed(self._started_application_providers):
                    try:
                        await provider.shutdown()
                    except BaseException as shutdown_error:
                        failures.append(shutdown_error)

        try:
            await super()._close(exception)
        except BaseException as close_error:
            failures.append(close_error)

        if failures:
            if exception is not None:
                failures.insert(0, exception)
            message = "Application shutdown failed."
            raise BaseExceptionGroup(
                message,
                failures,
            )

    @asynccontextmanager
    async def _lifespan(self, _asgi: FastAPI) -> AsyncGenerator[None]:
        """Pair FastAPI's lifespan with the application container.

        Args:
            _asgi: FastAPI host that owns the lifespan callback.

        Yields:
            Control while application services are active.
        """
        async with self:
            yield


__all__ = ["Application"]
