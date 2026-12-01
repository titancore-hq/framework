"""Compose application paths, repositories, providers, and lifecycle.

HTTP host construction belongs to the application skeleton's HTTP kernel.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Self, cast

from titanspan.config import Repository as ConfigRepository
from titanspan.container import Container
from titanspan.contracts import Application as ApplicationContract
from titanspan.facades import App
from titanspan.foundation.exceptions import ApplicationLifecycleError
from titanspan.support import Env

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable
    from types import TracebackType

    from titanspan.contracts.bootstrapper import Bootstrapper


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
        self._booted = False
        self._booting_callbacks: list[Callable[[Self], object]] = []
        self._booted_callbacks: list[Callable[[Self], object]] = []
        self._terminating_callbacks: list[Callable[[Self], object]] = []

        super().__init__(
            context={Env: None, ConfigRepository: None},
        )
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
        if self._bootstrapped or self._closed:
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
        bootstrappers: Iterable[object],
    ) -> None:
        """Run an externally supplied bootstrapper sequence once.

        Args:
            bootstrappers: Bootstrapper classes or ready instances.

        Raises:
            ApplicationLifecycleError: If the application is already closed.
        """
        if self._closed:
            message = "A closed application cannot be bootstrapped."
            raise ApplicationLifecycleError(message)

        if self.has_been_bootstrapped():
            return

        self._bootstrapped = True
        for bootstrapper in bootstrappers:
            instance = (
                bootstrapper()
                if isinstance(bootstrapper, type)
                else bootstrapper
            )
            bootstrapper_instance = cast(
                "Bootstrapper[Application]",
                instance,
            )
            bootstrapper_instance.bootstrap(self)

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

        for callback in self._booting_callbacks:
            callback(self)

        try:
            await super().startup()
        except BaseException:
            App.clear_application(self)
            raise
        self._booted = True
        for callback in self._booted_callbacks:
            callback(self)

    async def shutdown(self) -> None:
        """Close the application-owned container once.

        Repeated shutdown calls remain safe and terminal.
        """
        if self._closed:
            return

        try:
            for callback in self._terminating_callbacks:
                callback(self)
        finally:
            try:
                await super().shutdown()
            finally:
                App.clear_application(self)

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Run termination hooks when an application context exits.

        Args:
            exc_type: Exception class raised in the context, if any.
            exc: Exception raised in the context, if any.
            traceback: Traceback associated with the body exception.
        """
        del exc_type, traceback
        if not self._closed:
            try:
                for callback in self._terminating_callbacks:
                    callback(self)
            finally:
                try:
                    await self._close(exc)
                finally:
                    App.clear_application(self)
            return

        await self._close(exc)


__all__ = ["Application"]
