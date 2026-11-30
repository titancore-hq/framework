"""Verify architectural contracts exist under their owning domains.

Optional components must keep their contracts importable without runtime
implementations or optional infrastructure being initialized.
"""

from importlib import import_module
from typing import TYPE_CHECKING

import pytest

from titanspan import contracts
from titanspan.container import Container
from titanspan.container import Scope as ContainerScope
from titanspan.contracts.agents import AgentRunner as DomainAgentRunner
from titanspan.contracts.container import (
    ExecutionScope,
    ServiceContainer,
)
from titanspan.contracts.foundation import (
    ServiceProvider as ProviderContract,
)
from titanspan.foundation import ServiceProvider

if TYPE_CHECKING:
    from contextlib import AbstractAsyncContextManager

    from titanspan.contracts.container import ExecutionScope

pytestmark = [pytest.mark.unit, pytest.mark.architecture]


def test_required_contract_domains_are_importable() -> None:
    """Import each mandatory contract package by its canonical path.

    Contracts describe boundaries without importing concrete components.
    """
    domains = (
        "agents",
        "ai",
        "ai.memory",
        "auth",
        "cache",
        "collections",
        "concurrency",
        "config",
        "console",
        "container",
        "database",
        "events",
        "filesystem",
        "foundation",
        "hashing",
        "http",
        "logging",
        "pipeline",
        "queue",
        "routing",
        "support",
        "tools",
        "tools.mcp",
        "tools.retrieval",
        "validation",
        "workflows",
        "workflows.checkpoints",
    )

    for domain in domains:
        module = import_module(f"titanspan.contracts.{domain}")
        assert module.__file__ is not None


def test_public_contracts_keep_domain_identity_and_native_scopes() -> None:
    """Re-export canonical protocols and Dishka's scope type.

    Contract identities stay stable across domain and top-level imports.
    """
    container = Container()
    provider = ServiceProvider(container)
    container_contract: ServiceContainer = container
    provider_contract: ProviderContract = provider
    scope_context: AbstractAsyncContextManager[ExecutionScope] = (
        container.scope()
    )

    assert contracts.AgentRunner is DomainAgentRunner
    assert contracts.Scope is ContainerScope
    assert isinstance(container, ServiceContainer)
    assert isinstance(provider, ProviderContract)
    assert container_contract is container
    assert provider_contract is provider
    assert scope_context is not None
