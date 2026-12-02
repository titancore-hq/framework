"""Compose application paths, repositories, providers, and lifecycle.

HTTP host construction belongs to the application skeleton's HTTP kernel.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Self

from titancore.config import Repository as ConfigRepository
from titancore.container import Container
from titancore.contracts import Application as ApplicationContract
from titancore.facades import App
from titancore.foundation.exceptions import ApplicationLifecycleError
from titancore.support import Env
from titancore.support.helpers import collect_garbage

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable
    from contextlib import AbstractContextManager
    from types import TracebackType

    from titancore.contracts.foundation.bootstrapper import Bootstrapper


class Application(Container, ApplicationContract):
    """Own application paths, bootstrap lifecycle, and service composition.

    The application composes dependencies without owning a second registry.
    """

    def __init__(
        self,
        base_path: str | Path | None = None,
    ) -> None:
        """Create application composition and its lifecycle state.

        Args:
            base_path: Trusted application root. The current working
                directory is used when omitted.
        """
        root = Path.cwd() if base_path is None else Path(base_path)

        self._base_path = root.expanduser().resolve()
        self._environment_file = ".env"
        self._bootstrapped = False
        self._bootstrapping = False
        self._booted = False
        self._shutdown_collected = False
        self._facade_context: AbstractContextManager[None] | None = None
        self._booting_callbacks: list[Callable[[Self], object]] = []
        self._booted_callbacks: list[Callable[[Self], object]] = []
        self._terminating_callbacks: list[Callable[[Self], object]] = []

        super().__init__(
            context={Env: None, ConfigRepository: None},
        )
        self.alias(type(self), ApplicationContract)
        self.alias(type(self), "app")
        App.set_application(self)

    @property
    def base_path(self) -> Path:
        """Return the resolved application root.

        Returns:
            The root selected when this application was constructed.
        """
        return self._base_path

    def __getitem__(self, key: object) -> object:
        """Resolve an application registration through array access.

        Environment and configuration keys are unavailable until their
        bootstrapters register them through the public container API.

        Args:
            key: Registration key to resolve.

        Returns:
            The resolved application registration.

        Raises:
            ApplicationLifecycleError: If a built-in repository is requested
                before bootstrap has registered it.
        """
        if key in ("env", "config") and not self.bound(key):
            message = f"The application registration [{key}] is not ready."
            raise ApplicationLifecycleError(message)
        return super().__getitem__(key)

    @property
    def environment_file_path(self) -> Path:
        """Return the full path to the environment file.

        Returns:
            The configured environment file beneath the application root.
        """
        return self.path(self._environment_file)

    def path(self, *parts: str) -> Path:
        """Join trusted path segments beneath the application root.

        Args:
            *parts: Trusted relative path segments.

        Returns:
            The joined path. This helper does not validate untrusted input.
        """
        return self._base_path.joinpath(*parts)

    def load_environment_from(self, file: str) -> Self:
        """Select the environment file loaded during bootstrap.

        Args:
            file: Trusted filename relative to the application root.

        Returns:
            This application for fluent configuration.

        Raises:
            ApplicationLifecycleError: If bootstrap or shutdown has begun.
        """
        if self._bootstrapping or self._bootstrapped or self._closed:
            message = (
                "The environment file cannot be changed after "
                "bootstrap or shutdown."
            )
            raise ApplicationLifecycleError(message)

        self._environment_file = file
        return self

    def has_been_bootstrapped(self) -> bool:
        """Determine if the application has been bootstrapped.

        Returns:
            Whether environment and configuration loading has completed.
        """
        return self._bootstrapped

    def bootstrap_with(
        self,
        bootstrappers: Iterable[
            Bootstrapper[ApplicationContract]
            | type[Bootstrapper[ApplicationContract]]
        ],
    ) -> None:
        """Run an externally supplied bootstrapper sequence once.

        Args:
            bootstrappers: Bootstrapper classes or ready instances.

        Raises:
            ApplicationLifecycleError: If closed or already bootstrapping.
        """
        if self._closed:
            message = "A closed application cannot be bootstrapped."
            raise ApplicationLifecycleError(message)

        if self.has_been_bootstrapped():
            return

        if self._bootstrapping:
            message = "Application bootstrap is already running."
            raise ApplicationLifecycleError(message)

        self._bootstrapping = True
        try:
            for bootstrapper in bootstrappers:
                instance = (
                    bootstrapper()
                    if isinstance(bootstrapper, type)
                    else bootstrapper
                )
                instance.bootstrap(self)
            self._bootstrapped = True
        finally:
            self._bootstrapping = False

    def booting(self, callback: Callable[[Self], object]) -> Self:
        """Register a callback before application startup.

        Args:
            callback: Synchronous callback receiving this application.

        Returns:
            This application for fluent composition.
        """
        self._booting_callbacks.append(callback)
        return self

    def booted(self, callback: Callable[[Self], object]) -> Self:
        """Register a callback after application startup.

        Args:
            callback: Synchronous callback receiving this application.

        Returns:
            This application for fluent composition.
        """
        self._booted_callbacks.append(callback)
        if self._booted:
            callback(self)
        return self

    def terminating(self, callback: Callable[[Self], object]) -> Self:
        """Register a callback before application shutdown.

        Args:
            callback: Synchronous callback receiving this application.

        Returns:
            This application for fluent composition.
        """
        self._terminating_callbacks.append(callback)
        return self

    def is_booted(self) -> bool:
        """Determine whether application startup completed.

        Returns:
            Whether the application has completed its startup callbacks.
        """
        return self._booted

    async def startup(self) -> None:
        """Start the application and make its services available.

        Raises:
            ApplicationLifecycleError: If startup already completed or the
                application has been shut down.
        """
        if self._closed or self._started:
            message = "Application startup is only available once."
            raise ApplicationLifecycleError(message)

        try:
            for callback in self._booting_callbacks:
                callback(self)
            await super().startup()
            self._booted = True
            for callback in self._booted_callbacks:
                callback(self)
        except BaseException as error:
            await self._close(error)
            raise

    async def __aenter__(self) -> Self:
        """Start the application and select it for facade resolution.

        The selection also applies to startup callbacks.
        """
        scope = App.using(self)
        scope.__enter__()
        try:
            await self.startup()
        except BaseException:
            scope.__exit__(None, None, None)
            raise
        self._facade_context = scope
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Shut down and restore the enclosing facade owner.

        Cleanup handles application errors while the scope remains selected.
        """
        try:
            await super().__aexit__(exc_type, exc, traceback)
        finally:
            if self._facade_context is not None:
                self._facade_context.__exit__(None, None, None)
                self._facade_context = None

    async def _close(self, exception: BaseException | None) -> None:
        """Finalize application resources from every lifecycle exit.

        Run all termination callbacks even when one fails.
        """
        failures: list[BaseException] = []
        callbacks = self._terminating_callbacks.copy()
        self._terminating_callbacks.clear()
        try:
            for callback in callbacks:
                try:
                    callback(self)
                except BaseException as error:
                    failures.append(error)
            await super()._close(exception)
        finally:
            self._booted = False
            App.clear_application(self)
            if not self._shutdown_collected:
                self._shutdown_collected = True
                collect_garbage()
        if failures:
            message = "Application termination failed."
            raise BaseExceptionGroup(message, failures)


__all__ = ["Application"]
