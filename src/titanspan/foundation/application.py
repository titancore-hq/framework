"""Compose application paths, repositories, providers, and lifecycle.

HTTP host construction belongs to the application skeleton's HTTP kernel.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Self

from titanspan.config import Repository as ConfigRepository
from titanspan.container import Container
from titanspan.contracts import Application as ApplicationContract
from titanspan.foundation.bootstrap import (
    BootstrapperDefinition,
    default_bootstrappers,
)
from titanspan.foundation.exceptions import ApplicationLifecycleError
from titanspan.support import Env

if TYPE_CHECKING:
    from collections.abc import Iterable

    from titanspan.foundation.bootstrap import BootstrapperDefinition


class Application(Container, ApplicationContract):
    """Own application paths, bootstrap lifecycle, and service composition.

    The application composes dependencies without owning a second registry.
    """

    def __init__(
        self,
        base_path: str | Path | None = None,
        *,
        providers: tuple[object, ...] = (),
        bootstrappers: Iterable[BootstrapperDefinition] | None = None,
    ) -> None:
        """Create application composition and its lifecycle state.

        Args:
            base_path: Trusted application root. The current working
                directory is used when omitted.
            providers: Providers used to build the application graph.
            bootstrappers: Optional bootstrapper classes or instances. The
                framework defaults are used when omitted.
        """
        root = Path.cwd() if base_path is None else Path(base_path)

        self._base_path = root.expanduser().resolve()
        self._environment_file = ".env"
        self._bootstrappers = tuple(
            default_bootstrappers() if bootstrappers is None else bootstrappers
        )
        self._bootstrapped = False

        super().__init__(
            providers=providers,
            context={Env: None, ConfigRepository: None},
        )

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

    def bootstrap(self) -> None:
        """Load environment and configuration values before startup.

        Raises:
            ApplicationLifecycleError: If the application is already closed.
        """
        if self._closed:
            message = "A closed application cannot be bootstrapped."
            raise ApplicationLifecycleError(message)

        self.bootstrap_with(self._bootstrappers)

    def bootstrap_with(
        self,
        bootstrappers: Iterable[BootstrapperDefinition],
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
            instance.bootstrap(self)

    async def startup(self) -> None:
        """Bootstrap the application and make its services available.

        Raises:
            ApplicationLifecycleError: If startup already completed or the
                application has been shut down.
        """
        self.bootstrap()
        await super().startup()

    async def shutdown(self) -> None:
        """Close the application-owned container once.

        Repeated shutdown calls remain safe and terminal.
        """
        await super().shutdown()


__all__ = ["Application"]
