"""Verify the framework-shaped application container boundary.

The tests exercise registrations through the public container while keeping
the native dependency engine an implementation detail.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

import pytest
from tests.unit.container.failing_native import FailingNativeContainer
from tests.unit.container.replacement import Replacement
from tests.unit.container.service import Service
from tests.unit.container.singleton import Singleton

from titanspan.container import Container
from titanspan.container import container as container_module
from titanspan.contracts.container import Container as ContainerContract
from titanspan.foundation import ApplicationLifecycleError

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from dishka import AsyncContainer, Provider

pytestmark = pytest.mark.unit


def test_container_implements_framework_contract() -> None:
    """Expose the documented container contract at runtime.

    The public class must satisfy the stable framework-facing interface.
    """
    container = Container()

    assert isinstance(container, ContainerContract)


def test_bind_make_and_rebind_services() -> None:
    """Register transient services and replace their concrete type.

    A regular binding creates a fresh object for each resolution, while a
    rebind changes future resolutions to the replacement concrete type.
    """
    container = Container()

    assert container.bind(Service, Service) is container
    assert container.bound(Service)
    assert not container.resolved(Service)

    first = container.make(Service)
    second = container.make(Service)

    assert isinstance(first, Service)
    assert isinstance(second, Service)
    assert first is not second
    assert container.resolved(Service)

    assert container.rebind(Service, Replacement) is container
    replacement = container.make(Service)

    assert isinstance(replacement, Replacement)


def test_singleton_and_instance_share_registered_objects() -> None:
    """Keep singleton and instance registrations stable across resolutions.

    Singleton factories are cached by the underlying resolver, while an
    instance registration always returns the exact object supplied by the
    caller.
    """
    container = Container()
    container.singleton(Singleton, Singleton)

    assert container.make(Singleton) is container.make(Singleton)

    value = object()
    assert container.instance("value", value) is container
    assert container.make("value") is value
    assert container.resolved("value")

    container.forget_instance("value")

    assert not container.bound("value")


def test_array_access_reads_and_registers_instances() -> None:
    """Expose framework-style array access over public registrations.

    Array reads resolve a key and array assignment delegates to instance
    registration without introducing a separate storage mechanism.
    """
    container = Container()
    value = object()

    container["value"] = value

    assert container["value"] is value


def test_conditional_bindings_aliases_and_flush() -> None:
    """Cover conditional registration and alias operations.

    framework-style helpers should preserve existing bindings and support
    alternate keys without creating another resolution registry.
    """
    container = Container()

    assert container.bind_if(Service, Replacement) is container
    container.bind_if(Service, Service)
    assert isinstance(container.make(Service), Replacement)

    container.flush()
    assert not container.bound(Service)

    assert container.singleton_if(Service, Service) is container
    container.singleton_if(Service, Replacement)
    container.alias(Service, "service")
    assert container.bound("service")
    assert isinstance(container.make("service"), Service)

    aliases = cast("dict[object, object]", vars(container)["_aliases"])
    aliases.update({"cycle-a": "cycle-b", "cycle-b": "cycle-a"})
    with pytest.raises(ValueError, match="cannot form a cycle"):
        container.bound("cycle-a")


def test_make_parameters_and_callback_resolution() -> None:
    """Resolve explicit factory parameters and callback arguments.

    The callback helper resolves typed dependencies and honors explicit
    parameters and defaults while rejecting literal bindings.
    """
    container = Container(context={str: ""}).instance(Service, Service())

    def factory(name: str) -> str:
        """Return an explicitly supplied factory value.

        The factory makes framework-style constructor parameters observable.
        """
        return name

    container.bind("named", factory)
    assert container.make("named", {"name": "Titanspan"}) == "Titanspan"

    container.singleton("shared", factory)
    shared = container.make("shared", {"name": "Shared"})
    assert container.make("shared") is shared

    container.bind("literal", object())
    with pytest.raises(TypeError, match="does not accept parameters"):
        container.make("literal", {"unused": True})

    def callback(
        service: Service,
        suffix: str = "!",
    ) -> tuple[Service, str]:
        """Return resolved and explicitly supplied callback values.

        The callback makes argument resolution observable.
        """
        return service, suffix

    value = container.call(callback, {"suffix": "?"})
    assert value == (container.make(Service), "?")

    def unregistered(value: object) -> object:
        """Return an unregistered value for callback error coverage.

        The missing factory exercises the public error boundary.
        """
        return value

    with pytest.raises(TypeError, match="Cannot resolve parameter"):
        container.call(unregistered)

    with pytest.raises(TypeError, match="Cannot resolve parameter"):
        container.call(cast("Callable[..., object]", len))


def test_non_callable_binding_and_context_mutation() -> None:
    """Resolve a literal binding through the public instance API.

    Literal values use the application context path rather than a factory.
    """
    container = Container()
    value = object()
    container.instance("value", value)

    assert container.make("value") is value


@pytest.mark.anyio
async def test_registration_mutations_are_rejected_after_lifecycle() -> None:
    """Reject graph mutations after startup and terminal shutdown.

    Rebuilding an active graph could detach resources from their owner.
    """
    container = Container()

    async with container:
        with pytest.raises(ApplicationLifecycleError):
            container.bind(Service, Service)

    with pytest.raises(ApplicationLifecycleError):
        container.flush()


@pytest.mark.anyio
async def test_services_expose_async_resolution_after_startup() -> None:
    """Resolve a public registration through the started services facade.

    Callers receive the framework-shaped container rather than the native
    dependency-engine object.
    """
    container = Container()
    container.singleton(Singleton, Singleton)

    async with container:
        assert container.services is container
        value = await container.services.get(Singleton)

    assert isinstance(value, Singleton)


def test_container_delegates_native_creation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Pass providers and context to the native factory unchanged.

    Public registrations remain an adapter over one native resolver.
    """
    native = FailingNativeContainer()
    captured: dict[str, object] = {}

    def make_native(
        *providers: Provider,
        context: Mapping[object, object] | None = None,
    ) -> AsyncContainer:
        """Capture native factory arguments for the delegation assertion.

        The captured values prove the facade delegates context unchanged.
        """
        captured["providers"] = providers
        captured["context"] = context
        return cast("AsyncContainer", native)

    monkeypatch.setattr(
        container_module,
        "_make_async_container",
        make_native,
    )
    marker = object()

    container = Container(context={str: marker})

    assert captured["context"] == {str: marker, Container: container}
    assert len(cast("tuple[Provider, ...]", captured["providers"])) == 1


@pytest.mark.anyio
async def test_container_closes_native_after_startup_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Close the native resolver when startup raises.

    Failed startup remains terminal and preserves the original exception.
    """
    native = FailingNativeContainer()

    def make_native(
        *providers: Provider,
        context: Mapping[object, object] | None = None,
    ) -> AsyncContainer:
        """Return the fake resolver configured to fail on startup.

        The facade receives the same fake instance created by the test.
        """
        del providers, context
        return cast("AsyncContainer", native)

    monkeypatch.setattr(
        container_module,
        "_make_async_container",
        make_native,
    )
    container = Container()

    with pytest.raises(RuntimeError, match="native startup failed") as error:
        await container.startup()

    assert native.closed_exception is error.value
    with pytest.raises(ApplicationLifecycleError):
        _ = container.services
