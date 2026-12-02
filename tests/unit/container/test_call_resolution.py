"""Verify Python callable annotation ownership through public APIs.

Constructor and instance callbacks use the same container resolution rules.
"""

from functools import partial

import pytest
from tests.unit.container.callable_consumer import CallableConsumer
from tests.unit.container.constructor_consumer import ConstructorConsumer
from tests.unit.container.service import Service

from titancore.container import Container

pytestmark = pytest.mark.unit


def test_call_resolves_postponed_constructor_annotations() -> None:
    """Construct a class using the constructor's actual service type.

    Explicit parameters continue to override dependency resolution.
    """
    container = Container()
    service = Service()
    container.instance(Service, service)
    result = container.call(ConstructorConsumer)
    assert isinstance(result, ConstructorConsumer)
    assert result.service is service
    override = Service()
    result = container.call(ConstructorConsumer, {"service": override})
    assert isinstance(result, ConstructorConsumer)
    assert result.service is override


def test_call_resolves_callable_instance_annotations() -> None:
    """Resolve instance call dependencies from its annotated method.

    The object itself is not a valid get_type_hints target.
    """
    container = Container()
    service = Service()
    container.instance(Service, service)
    assert container.call(CallableConsumer()) is service


def test_call_resolves_partially_bound_function() -> None:
    """Retain bound arguments while resolving remaining dependencies.

    Partial functions keep their original annotation namespace.
    """

    def select(service: Service, label: str) -> tuple[Service, str]:
        """Return the dependency and explicit bound label.

        Args:
            service: Injected dependency.
            label: Value bound by the partial callback.

        Returns:
            Both inputs without changing their identity.
        """
        return service, label

    container = Container()
    service = Service()
    container.instance(Service, service)
    assert container.call(partial(select, label="ready")) == (service, "ready")


def test_call_preserves_python_parameter_kinds() -> None:
    """Invoke positional-only and variadic callbacks using Python semantics.

    Signature binding retains defaults before explicitly supplied arguments.
    """

    def select(
        first: str = "default", second: str = "other", /, **extra: str
    ) -> tuple[str, str, dict[str, str]]:
        """Return the supplied positional defaults and keyword values.

        Args:
            first: Optional leading positional argument.
            second: Optional trailing positional argument.
            extra: Additional explicit keyword arguments.

        Returns:
            The values seen by Python's invocation boundary.
        """
        return first, second, extra

    container = Container()
    assert container.call(select, {"second": "chosen", "label": "value"}) == (
        "default",
        "chosen",
        {"label": "value"},
    )


def test_call_preserves_unexpected_argument_errors() -> None:
    """Keep Python's rejection of unsupported explicit parameters.

    Signature adaptation must never silently discard application input.
    """

    def select() -> None:
        """Accept no parameters.

        Python rejects any explicit argument before this body is entered.
        """

    with pytest.raises(TypeError, match="unexpected keyword"):
        Container().call(select, {"unexpected": True})
