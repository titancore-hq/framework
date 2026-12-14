"""Verify failed registrations leave the delegated graph usable.

Public errors retain their native cause without exposing native API types.
"""

import pytest

from titancore.container import Container, Provider, Scope
from titancore.container.exceptions import (
    ServiceRegistrationError,
    ServiceResolutionError,
)
from titancore.contracts.container import Container as ContainerContract

pytestmark = pytest.mark.unit
VALUE = 2


def test_failed_registration_preserves_instances_and_aliases() -> None:
    """Recover from a deferred graph failure and a rejected alias.

    Bindings validate when the graph next rebuilds, and repairing the
    missing dependency makes previously registered values usable again.
    """
    container = Container()
    marker = object()
    container.instance(str, marker)
    container.alias(str, "marker")

    def missing(value: int) -> bytes:
        """Declare a dependency absent from the graph.

        Args:
            value: Missing dependency.

        Returns:
            Encoded value.
        """
        return bytes(value)

    container.bind(bytes, missing)
    with pytest.raises(ServiceRegistrationError):
        container.make(bytes)
    with pytest.raises(ValueError, match="alias must differ"):
        container.alias(str, str)
    container.instance(int, VALUE)
    assert container.make(bytes) == b"\x00\x00"
    assert container.make("marker") is marker
    assert container.resolved("marker")
    assert container.make(ContainerContract) is container
    container.forget_instance(int)
    with pytest.raises(ServiceRegistrationError):
        container.make(bytes)
    container.instance(int, VALUE)
    assert container.make(bytes) == b"\x00\x00"
    assert container.make(int) == VALUE


def test_provider_aliases_share_resolution_state() -> None:
    """Track resolution through aliases supplied by providers.

    Alias factories remain owned by the delegated resolver.
    """
    provider = Provider()
    provider.provide_service(object, scope=Scope.APP)
    provider.alias_service(object, "object")
    container = Container(providers=(provider,))
    assert not container.resolved("object")
    assert container.make("object") is container.make(object)
    assert container.resolved("object")
    with pytest.raises(ServiceResolutionError) as failure:
        container.make("missing")
    assert failure.value.__cause__ is not None


@pytest.mark.anyio
async def test_async_resolution_uses_framework_errors() -> None:
    """Translate missing asynchronous registrations consistently.

    The original resolver failure remains available for diagnostics.
    """
    async with Container() as container:
        with pytest.raises(ServiceResolutionError) as failure:
            await container.get("missing")
        assert failure.value.__cause__ is not None


def test_providers_can_be_registered_as_one_graph() -> None:
    """Resolve dependencies across an atomic batch of service providers.

    Related providers need not be arranged in dependency order.
    """

    def encode(value: int) -> bytes:
        """Encode the provided integer.

        Args:
            value: Application value.

        Returns:
            Encoded value.
        """
        return bytes(value)

    def number() -> int:
        """Supply the dependency declared by another provider.

        Returns:
            A small integer.
        """
        return VALUE

    dependent = Provider()
    dependent.provide_service(encode, scope=Scope.APP)
    source = Provider()
    source.provide_service(number, scope=Scope.APP)
    container = Container()
    with pytest.raises(ServiceRegistrationError):
        container.register(dependent, Provider())
    assert not container.bound(bytes)
    assert Container().register(provider=source).make(int) == VALUE
    assert container.register(dependent, source) is container
    assert container.make(bytes) == b"\x00\x00"
