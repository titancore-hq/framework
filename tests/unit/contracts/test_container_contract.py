"""Verify the Laravel-shaped container contract declaration.

The contract keeps application code independent of the implementation.
"""

from __future__ import annotations

import pytest

from titanspan.contracts.container import Container

pytestmark = pytest.mark.unit


def test_container_contract_declares_laravel_registration_operations() -> None:
    """Declare the core Laravel-style registration and resolution methods.

    The names form the public compatibility boundary for application code.
    """
    expected = {
        "bind",
        "singleton",
        "instance",
        "register",
        "rebind",
        "bound",
        "resolved",
        "make",
        "get",
        "forget_instance",
        "flush",
    }

    assert expected <= set(Container.__dict__)
