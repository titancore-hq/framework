"""Provide the public application container facade.

The facade exposes framework-shaped registration methods while delegating
dependency construction and lifecycle cleanup to the configured resolver.
"""

from __future__ import annotations

import inspect
from typing import TYPE_CHECKING, Self, TypeVar, cast, get_type_hints, overload

from dishka import AsyncContainer as _AsyncContainer
from dishka import DependencyKey as _DependencyKey
from dishka import Provider as _ResolverProvider
from dishka import Scope as _ResolverScope
from dishka import make_async_container as _make_async_container

from titanspan.container.binding import Binding
from titanspan.container.exceptions import ApplicationLifecycleError
from titanspan.container.provider import adapt_provider
from titanspan.contracts.container import Container as ContainerContract

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from types import TracebackType

T = TypeVar("T")


class Container(ContainerContract):
    """Expose a small framework-shaped facade over the native resolver.

    Registration and lifecycle work remain delegated to the configured
    dependency engine.
    """

    def __init__(
        self,
        *,
        providers: tuple[object, ...] = (),
        context: Mapping[object, object] | None = None,
    ) -> None:
        """Create a container with providers and application context.

        Args:
            providers: Native providers used to build the dependency graph.
            context: Application-scoped values available to providers.
        """
        self._providers = [adapt_provider(provider) for provider in providers]
        self._base_context = dict(context or {})
        self._context: dict[object, object] = {}
        self._bindings: dict[object, Binding] = {}
        self._aliases: dict[object, object] = {}
        self._resolved: set[object] = set()
        self._native = self._build_native()
        self._started = False
        self._closed = False

    def __getitem__(self, abstract: object) -> object:
        """Resolve a registration through array-style container access.

        Args:
            abstract: Key whose registration should be resolved.

        Returns:
            The resolved registration.
        """
        return self.make(abstract)

    def __setitem__(self, abstract: object, value: object) -> None:
        """Register an instance through array-style container access.

        Args:
            abstract: Key used to retrieve the instance.
            value: Instance returned for the key.
        """
        self.instance(abstract, value)

    def register(self, provider: object) -> Self:
        """Register one native provider before container startup.

        Args:
            provider: Native provider whose dependencies join this graph.

        Returns:
            This container for fluent application composition.
        """
        self._ensure_mutable()
        self._providers.append(adapt_provider(provider))
        self._rebuild_native()
        return self

    @property
    def services(self) -> Self:
        """Return this active public services facade.

        Raises:
            ApplicationLifecycleError: If startup has not completed or the
                container has already shut down.
        """
        if not self._started or self._closed:
            message = "Application services are available after startup."
            raise ApplicationLifecycleError(message)
        return self

    def bind(
        self,
        abstract: object,
        concrete: object | None = None,
        *,
        shared: bool = False,
    ) -> Self:
        """Register a transient or shared concrete implementation.

        Args:
            abstract: Key used by callers when resolving the service.
            concrete: Class or factory used to construct the service. The
                abstract key is used when omitted.
            shared: Whether one instance should be reused for the key.

        Returns:
            This container for fluent registration.
        """
        self._ensure_mutable()
        key = self._canonical(abstract)
        implementation = abstract if concrete is None else concrete
        self._bindings[key] = Binding(implementation, shared)
        self._resolved.discard(key)
        self._rebuild_native()
        return self

    def singleton(
        self,
        abstract: object,
        concrete: object | None = None,
    ) -> Self:
        """Register a shared concrete implementation.

        Args:
            abstract: Key used by callers when resolving the service.
            concrete: Class or factory used to construct the service.

        Returns:
            This container for fluent registration.
        """
        return self.bind(abstract, concrete, shared=True)

    def instance(self, abstract: object, value: object) -> Self:
        """Register an already-created instance.

        Args:
            abstract: Key used by callers when resolving the value.
            value: Object returned for every resolution.

        Returns:
            This container for fluent registration.
        """
        self._ensure_mutable()
        key = self._canonical(abstract)
        self._bindings[key] = Binding(abstract, True, value)
        self._resolved.add(key)
        self._rebuild_native()
        return self

    def rebind(
        self,
        abstract: object,
        concrete: object | None = None,
        *,
        shared: bool = False,
    ) -> Self:
        """Replace an existing registration.

        Args:
            abstract: Key whose registration should be replaced.
            concrete: New class or factory used for construction.
            shared: Whether the replacement should be cached.

        Returns:
            This container for fluent registration.
        """
        return self.bind(abstract, concrete, shared=shared)

    def bind_if(
        self,
        abstract: object,
        concrete: object | None = None,
        *,
        shared: bool = False,
    ) -> Self:
        """Register a binding only when the key is not already bound.

        Args:
            abstract: Key used by callers when resolving the service.
            concrete: Class or factory used to construct the service.
            shared: Whether one instance should be reused for the key.

        Returns:
            This container for fluent registration.
        """
        if not self.bound(abstract):
            self.bind(abstract, concrete, shared=shared)
        return self

    def singleton_if(
        self,
        abstract: object,
        concrete: object | None = None,
    ) -> Self:
        """Register a singleton only when the key is not already bound.

        Args:
            abstract: Key used by callers when resolving the service.
            concrete: Class or factory used to construct the service.

        Returns:
            This container for fluent registration.
        """
        if not self.bound(abstract):
            self.singleton(abstract, concrete)
        return self

    def alias(self, abstract: object, alias: object) -> Self:
        """Register an alternate key for an existing abstract key.

        Args:
            abstract: Existing registration key.
            alias: Alternate key accepted by resolution methods.

        Returns:
            This container for fluent registration.
        """
        self._ensure_mutable()
        self._aliases[alias] = self._canonical(abstract)
        return self

    def bound(self, abstract: object) -> bool:
        """Determine whether an abstract key has a registration.

        Args:
            abstract: Key to inspect.

        Returns:
            Whether the resolver has a factory or context value for the key.
        """
        canonical = self._canonical(abstract)
        if canonical in self._bindings or canonical in self._base_context:
            return True
        key = _DependencyKey(canonical, "")
        registry = self._native.registry
        while registry is not None:
            if registry.get_factory(key) is not None:
                return True
            registry = registry.child_registry
        return False

    def resolved(self, abstract: object) -> bool:
        """Determine whether an abstract key has been resolved.

        Args:
            abstract: Key to inspect.

        Returns:
            Whether a resolution or instance registration exists.
        """
        key = self._canonical(abstract)
        binding = self._bindings.get(key)
        return key in self._resolved or (
            binding is not None and binding.has_instance()
        )

    def make(
        self,
        abstract: object,
        parameters: Mapping[str, object] | None = None,
    ) -> object:
        """Resolve an abstract key synchronously.

        Args:
            abstract: Key to resolve.
            parameters: Explicit constructor or factory arguments.

        Returns:
            The resolved service.

        Raises:
            TypeError: If parameters target a non-callable registration.
        """
        self._ensure_open()
        key = self._canonical(abstract)
        if parameters is not None:
            binding = self._bindings.get(key)
            if binding is not None and binding.shared:
                self._ensure_mutable()
            source = abstract if binding is None else binding.concrete
            if not callable(source):
                message = f"Binding [{key}] does not accept parameters."
                raise TypeError(message)
            value = self.call(source, parameters)
            if binding is not None and binding.shared:
                self._bindings[key] = Binding(
                    binding.concrete,
                    binding.shared,
                    value,
                )
                self._rebuild_native()
            self._resolved.add(key)
            return value

        value = self._native.get_sync(key)
        self._resolved.add(key)
        return value

    @overload
    async def get(self, abstract: type[T]) -> T:
        """Resolve a typed abstract key asynchronously.

        This overload preserves the concrete return type for callers.
        """

    @overload
    async def get(self, abstract: object) -> object:
        """Resolve an untyped abstract key asynchronously.

        This overload supports string and non-type abstract keys.
        """

    async def get(self, abstract: object) -> object:
        """Resolve an abstract key asynchronously.

        Args:
            abstract: Key to resolve.

        Returns:
            The resolved service.
        """
        key = self._canonical(abstract)
        self._ensure_open()
        value = await self._native.get(key)
        self._resolved.add(key)
        return value

    def call(
        self,
        callback: Callable[..., object],
        parameters: Mapping[str, object] | None = None,
    ) -> object:
        """Invoke a callback with supplied or resolved arguments.

        Args:
            callback: Callable to invoke.
            parameters: Explicit argument values keyed by parameter name.

        Returns:
            The callback result.

        Raises:
            TypeError: If a required parameter has no annotation or value.
        """
        values = dict(parameters or {})
        signature = inspect.signature(callback)
        annotations = get_type_hints(callback)
        for name, parameter in signature.parameters.items():
            if (
                name in values
                or parameter.default is not inspect.Parameter.empty
            ):
                continue
            annotation = annotations.get(name, parameter.annotation)
            if annotation is inspect.Parameter.empty:
                message = f"Cannot resolve parameter '{name}'."
                raise TypeError(message)
            try:
                values[name] = self.make(annotation)
            except Exception as error:
                message = f"Cannot resolve parameter '{name}'."
                raise TypeError(message) from error
        return callback(**values)

    def forget_instance(self, abstract: object) -> Self:
        """Forget one instance or singleton registration.

        Args:
            abstract: Key whose cached value should be forgotten.

        Returns:
            This container for fluent calls.
        """
        self._ensure_mutable()
        key = self._canonical(abstract)
        binding = self._bindings.get(key)
        if binding is not None and binding.has_instance():
            del self._bindings[key]
        self._resolved.discard(key)
        self._rebuild_native()
        return self

    def flush(self) -> Self:
        """Forget all public bindings and aliases.

        Returns:
            This container after restoring its constructor context.
        """
        self._ensure_mutable()
        self._bindings.clear()
        self._aliases.clear()
        self._resolved.clear()
        self._rebuild_native()
        return self

    async def startup(self) -> None:
        """Start the native resolver once.

        Raises:
            ApplicationLifecycleError: If startup has already completed or
                the container has already shut down.
        """
        if self._closed or self._started:
            message = "Application startup is only available once."
            raise ApplicationLifecycleError(message)

        try:
            await self._native.__aenter__()
        except BaseException as exception:
            self._closed = True
            await self._native.close(exception)
            raise

        self._started = True

    async def shutdown(self) -> None:
        """Shut down the native resolver once.

        Repeated shutdown calls leave the lifecycle in its terminal state.
        """
        await self._close(None)

    async def __aenter__(self) -> Self:
        """Start the container for an asynchronous context.

        Returns:
            This active container.
        """
        await self.startup()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Shut down the container and pass the body exception through.

        Args:
            exc_type: Exception class raised in the context, if any.
            exc: Exception raised in the context, if any.
            traceback: Traceback associated with the body exception.
        """
        del exc_type, traceback
        await self._close(exc)

    def _native_container(self) -> _AsyncContainer:
        """Return the native resolver for framework integration code.

        Only framework integration boundaries call this private handoff.
        """
        return self._native

    def _canonical(self, abstract: object) -> object:
        """Resolve aliases until the registered abstract key is reached.

        Alias cycles are rejected before they can recurse indefinitely.
        """
        seen: set[object] = set()
        key = abstract
        while key in self._aliases:
            if key in seen:
                message = "Container aliases cannot form a cycle."
                raise ValueError(message)
            seen.add(key)
            key = self._aliases[key]
        return key

    def _build_native(self) -> _AsyncContainer:
        """Build one native resolver from providers and public bindings.

        The public binding records are translated into native providers.
        """
        self._context = {
            key: value
            for key, value in self._base_context.items()
            if key not in self._bindings
        }
        binding_provider = _ResolverProvider()
        has_provider_bindings = False
        for abstract, binding in self._bindings.items():
            if binding.has_instance():
                self._context[abstract] = binding.instance
                continue
            source = binding.concrete
            if not callable(source):
                self._context[abstract] = source
                continue
            source_callable = cast("type | Callable[..., object]", source)
            binding_provider.provide(
                source_callable,
                scope=_ResolverScope.APP,
                provides=abstract,
                cache=binding.shared,
                override=True,
            )
            has_provider_bindings = True

        providers = tuple(self._providers)
        if has_provider_bindings:
            providers += (binding_provider,)
        return _make_async_container(*providers, context=self._context)

    def _rebuild_native(self) -> None:
        """Replace the unstarted native graph after a public mutation.

        Mutations are intentionally limited to the pre-start lifecycle.
        """
        self._native = self._build_native()

    def _ensure_open(self) -> None:
        """Reject service resolution after shutdown.

        Registration-time synchronous lookups remain available.
        """
        if self._closed:
            message = "Application services are closed."
            raise ApplicationLifecycleError(message)

    def _ensure_mutable(self) -> None:
        """Reject registrations after startup or terminal shutdown.

        Rebuilding an active graph would detach resources from their owner.
        """
        if self._started or self._closed:
            message = "Container registrations must precede startup."
            raise ApplicationLifecycleError(message)

    async def _close(self, exception: BaseException | None) -> None:
        """Close the native resolver and mark the lifecycle terminal.

        Args:
            exception: Exception passed to native resource finalizers.
        """
        if self._closed:
            return

        self._started = False
        self._closed = True
        await self._native.close(exception)


__all__ = ["Container"]
