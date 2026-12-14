"""Compose application paths, repositories, providers, and lifecycle.

The HTTP kernel owns FastAPI host construction; ``create`` delegates to it.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Self, cast

from titancore.config import Repository as ConfigRepository
from titancore.container import Container, Provider
from titancore.contracts import Application as ApplicationContract
from titancore.contracts.routing import Router as RouterContract
from titancore.facades import App
from titancore.foundation.exceptions import ApplicationLifecycleError
from titancore.foundation.http.kernel import Kernel as HttpKernel
from titancore.support import Env
from titancore.support.helpers import collect_garbage

if TYPE_CHECKING:
    from collections.abc import Callable
    from contextlib import AbstractContextManager
    from types import TracebackType
    from typing import TypeGuard

    from fastapi import FastAPI
    from starlette.types import ExceptionHandler

    from titancore.contracts.foundation.application import MiddlewareSpec
    from titancore.contracts.foundation.bootstrapper import Bootstrapper


def _is_provider_type(value: object) -> TypeGuard[type[Provider]]:
    """Determine whether a value is a provider class.

    Args:
        value: Untrusted builder declaration to inspect.

    Returns:
        Whether the value is a provider subclass.
    """
    return isinstance(value, type) and issubclass(value, Provider)


def _is_provider_declaration(
    value: object,
) -> TypeGuard[type[Provider] | Provider]:
    """Determine whether a value is one provider declaration.

    Args:
        value: Untrusted builder declaration to inspect.

    Returns:
        Whether the value is a provider class or instance.
    """
    return isinstance(value, (Provider, type))


def _is_provider_iterable(value: object) -> TypeGuard[Iterable[object]]:
    """Determine whether a value iterates provider declarations.

    Args:
        value: Untrusted builder declaration to inspect.

    Returns:
        Whether the value is an iterable of declarations.
    """
    return isinstance(value, Iterable)


def _is_absolute_path(value: object) -> TypeGuard[str]:
    """Determine whether a value is an absolute health route path.

    Args:
        value: Untrusted builder declaration to inspect.

    Returns:
        Whether the value is a string starting with ``/``.
    """
    return isinstance(value, str) and value.startswith("/")


def _is_middleware_spec(value: object) -> TypeGuard[MiddlewareSpec]:
    """Determine whether a value is a middleware specification.

    Args:
        value: Untrusted builder declaration to inspect.

    Returns:
        Whether the value is a middleware class or a
        ``(class, options)`` pair.
    """
    if isinstance(value, type):
        return True
    if not isinstance(value, tuple):
        return False
    try:
        middleware_class = cast("object", value[0])
        options = cast("object", value[1])
    except IndexError:
        return False
    return isinstance(middleware_class, type) and isinstance(options, Mapping)


def _is_exception_type(value: object) -> TypeGuard[type[Exception]]:
    """Determine whether a value is an exception class.

    Args:
        value: Untrusted builder declaration to inspect.

    Returns:
        Whether the value is an ``Exception`` subclass.
    """
    return isinstance(value, type) and issubclass(value, Exception)


def _is_exception_handler(value: object) -> TypeGuard[ExceptionHandler]:
    """Determine whether a value is callable as an exception handler.

    Args:
        value: Untrusted builder declaration to inspect.

    Returns:
        Whether the value is callable.
    """
    return callable(value)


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
        self._routing_router: RouterContract | None = None
        self._api_path: Path | None = None
        self._commands_path: Path | None = None
        self._health_paths: tuple[str, ...] = ()
        self._middleware: tuple[MiddlewareSpec, ...] = ()
        self._exception_handlers: dict[type[Exception], ExceptionHandler] = {}
        self._http_kernel: HttpKernel | None = None

        super().__init__(
            context={Env: None, ConfigRepository: None},
        )
        self.alias(type(self), ApplicationContract)
        App.set_application(self)

    @classmethod
    def configure(cls, base_path: str | Path) -> Self:
        """Create an application rooted at the given trusted path.

        Args:
            base_path: Trusted application root.

        Returns:
            The composed application ready for fluent builder calls.
        """
        return cls(base_path)

    @property
    def base_path(self) -> Path:
        """Return the resolved application root.

        Returns:
            The root selected when this application was constructed.
        """
        return self._base_path

    def __getitem__(self, key: object) -> object:
        """Resolve an application registration through array access.

        The environment and configuration repositories are unavailable
        until their bootstrappers register them through the public
        container API.

        Args:
            key: Registration key to resolve.

        Returns:
            The resolved application registration.

        Raises:
            ApplicationLifecycleError: If a built-in repository is requested
                before bootstrap has registered it.
        """
        if key is Env or key is ConfigRepository:
            binding = self._bindings.get(self._canonical(key))
            if binding is None or not binding.has_instance():
                label = "env" if key is Env else "config"
                message = (
                    f"The application registration [{label}] is not ready."
                )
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

    def with_providers(
        self,
        *providers: (
            type[Provider] | Provider | Iterable[type[Provider] | Provider]
        ),
    ) -> Self:
        """Register application service providers with this application.

        Provider classes are constructed without arguments; providers
        needing constructor input are passed as instances, which are
        registered unchanged. Registration is immediate and atomic, so
        it must run before application startup.

        Args:
            providers: Provider classes, provider instances, or iterables
                of provider classes and instances.

        Returns:
            This application for fluent composition.

        Raises:
            TypeError: If a declaration is not a provider class or instance.
            ApplicationLifecycleError: If the container has already started.
        """
        flattened: list[object] = []
        for declaration in providers:
            if _is_provider_declaration(declaration):
                flattened.append(declaration)
            elif _is_provider_iterable(declaration):
                flattened.extend(declaration)
            else:
                flattened.append(declaration)
        resolved: list[Provider] = []
        for declaration in flattened:
            if isinstance(declaration, Provider):
                resolved.append(declaration)
            elif _is_provider_type(declaration):
                resolved.append(declaration())
            else:
                message = (
                    "Application providers must be provider classes "
                    "or instances."
                )
                raise TypeError(message)
        if resolved:
            self.register(*resolved)
        return self

    def with_routing(
        self,
        *,
        api: RouterContract | str | Path | None = None,
        commands: str | Path | None = None,
        health: Iterable[str] = (),
    ) -> Self:
        """Supply HTTP route catalogs, console routes, and health paths.

        The HTTP kernel consumes this configuration when it compiles
        routes. Supplying an API router or routes file replaces
        ``routes/api.py`` discovery. The console kernel loads the
        commands file instead of the conventional
        ``routes/console.py`` when one is supplied.

        Args:
            api: Router whose declarations the HTTP kernel compiles,
                or a routes file path loaded instead of discovering
                ``routes/api.py``.
            commands: Console routes file path, resolved against the
                application root when relative.
            health: Absolute paths served as simple health endpoints.

        Returns:
            This application for fluent composition.

        Raises:
            TypeError: If ``api`` is neither a router nor a path, or
                ``commands`` is not a string or path.
            ValueError: If a health path is not an absolute path.
        """
        for health_path in health:
            if not _is_absolute_path(health_path):
                message = "Health routes must be absolute paths."
                raise ValueError(message)
        if api is not None:
            api_candidate = cast("object", api)
            if isinstance(api_candidate, (str, Path)):
                candidate_path = Path(api_candidate)
                self._api_path = (
                    candidate_path
                    if candidate_path.is_absolute()
                    else self._base_path / candidate_path
                )
                self._routing_router = None
            elif isinstance(api_candidate, RouterContract):
                self._routing_router = api_candidate
                self._api_path = None
            else:
                message = "API routes must be a router or a path."
                raise TypeError(message)
        if commands is not None:
            commands_candidate = cast("object", commands)
            if not isinstance(commands_candidate, (str, Path)):
                message = "Commands must be a string or path."
                raise TypeError(message)
            candidate = Path(commands_candidate)
            self._commands_path = (
                candidate
                if candidate.is_absolute()
                else self._base_path / candidate
            )
        self._health_paths = tuple(
            dict.fromkeys([*self._health_paths, *health])
        )
        return self

    def with_middleware(
        self,
        *middleware: MiddlewareSpec,
    ) -> Self:
        """Add middleware classes applied by the HTTP kernel.

        Middleware is applied inside the kernel's own dispatch middleware,
        so application facades remain bound while it runs.

        Args:
            middleware: Middleware classes or ``(class, options)`` pairs.

        Returns:
            This application for fluent composition.

        Raises:
            TypeError: If a declaration is not a middleware class or pair.
        """
        message = (
            "Middleware must be middleware classes or (class, options) pairs."
        )
        for spec in middleware:
            if not _is_middleware_spec(spec):
                raise TypeError(message)
        self._middleware = (*self._middleware, *middleware)
        return self

    def with_exceptions[E: Exception](
        self,
        handlers: Mapping[type[E], ExceptionHandler],
    ) -> Self:
        """Add exception handlers applied by the HTTP kernel.

        Handlers registered for the same exception type as a kernel
        handler replace it; more specific handlers take precedence over
        the kernel's catch-all handler.

        Args:
            handlers: Exception types mapped to their handlers.

        Returns:
            This application for fluent composition.

        Raises:
            TypeError: If a key is not an exception type or a value is
                not callable.
        """
        for exc_type, handler in handlers.items():
            valid = _is_exception_type(exc_type) and _is_exception_handler(
                handler
            )
            if not valid:
                message = (
                    "Exception handlers must map exception types to callables."
                )
                raise TypeError(message)
            self._exception_handlers[exc_type] = handler
        return self

    def create(self) -> FastAPI:
        """Create the ASGI application for this application.

        The separate HTTP kernel owns the FastAPI host; this convenience
        composition creates it once for this application and returns its
        configured ASGI application. Application code that prefers
        explicit kernel ownership may instantiate the kernel directly.

        Returns:
            The configured FastAPI host owned by the HTTP kernel.
        """
        if self._http_kernel is None:
            self._http_kernel = HttpKernel(self)
        return self._http_kernel.asgi

    @property
    def routing_router(self) -> RouterContract | None:
        """Return the builder-supplied router, if any.

        Returns:
            Supplied router, or ``None`` for file-based discovery.
        """
        return self._routing_router

    @property
    def api_path(self) -> Path | None:
        """Return the builder-supplied API routes file path, if any.

        Returns:
            Resolved API routes file, or ``None`` for the conventional
            ``routes/api.py`` location.
        """
        return self._api_path

    @property
    def commands_path(self) -> Path | None:
        """Return the builder-supplied console routes path, if any.

        Returns:
            Resolved console routes file, or ``None`` for the
            conventional ``routes/console.py`` location.
        """
        return self._commands_path

    @property
    def health_paths(self) -> tuple[str, ...]:
        """Return the builder-supplied health route paths.

        Returns:
            Absolute health paths in supply order.
        """
        return self._health_paths

    @property
    def middleware(self) -> tuple[MiddlewareSpec, ...]:
        """Return the builder-supplied middleware specifications.

        Returns:
            Middleware classes and ``(class, options)`` pairs.
        """
        return self._middleware

    @property
    def exception_handlers(self) -> dict[type[Exception], ExceptionHandler]:
        """Return the builder-supplied exception handlers.

        Returns:
            A copy of the exception type to handler mapping.
        """
        return dict(self._exception_handlers)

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
