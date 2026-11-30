"""Verify canonical contract identities and Dishka boundary conformance.

Domain packages own public protocols. Top-level imports preserve identity.
"""

import pytest

from titanspan import contracts
from titanspan.container import Container, Scope
from titanspan.contracts.agents import AgentRunner
from titanspan.contracts.ai import AsyncModel, EmbeddingModel
from titanspan.contracts.ai.memory import PersistentMemory
from titanspan.contracts.collections import Collection
from titanspan.contracts.concurrency import ConcurrentExecutor
from titanspan.contracts.container import (
    AsyncServiceContainer,
    ExecutionScope,
    ServiceContainer,
    ServiceRegistry,
)
from titanspan.contracts.foundation import ServiceProvider as ProviderContract
from titanspan.contracts.tools.mcp import MCPServer
from titanspan.contracts.tools.retrieval import Retriever
from titanspan.contracts.workflows import WorkflowGraph
from titanspan.contracts.workflows.checkpoints import CheckpointStore
from titanspan.foundation import ServiceProvider

pytestmark = [pytest.mark.unit, pytest.mark.architecture]


def test_top_level_contract_exports_keep_canonical_identity() -> None:
    """Re-export each protocol without creating duplicate definitions.

    Component imports and top-level imports refer to the same object.
    """
    contracts_to_check: tuple[tuple[object, object], ...] = (
        (contracts.AgentRunner, AgentRunner),
        (contracts.AsyncModel, AsyncModel),
        (contracts.EmbeddingModel, EmbeddingModel),
        (contracts.PersistentMemory, PersistentMemory),
        (contracts.Collection, Collection),
        (contracts.ConcurrentExecutor, ConcurrentExecutor),
        (contracts.ExecutionScope, ExecutionScope),
        (contracts.ServiceContainer, ServiceContainer),
        (contracts.ServiceRegistry, ServiceRegistry),
        (contracts.ServiceProvider, ProviderContract),
        (contracts.Scope, Scope),
        (contracts.MCPServer, MCPServer),
        (contracts.Retriever, Retriever),
        (contracts.WorkflowGraph, WorkflowGraph),
        (contracts.CheckpointStore, CheckpointStore),
    )

    for top_level, domain_contract in contracts_to_check:
        assert top_level is domain_contract


def test_dishka_container_satisfies_current_container_contracts() -> None:
    """Type and runtime checks match the fluent native Container boundary.

    Dishka remains responsible for graph construction and resource ownership.
    """
    container = Container()
    full_contract: ServiceContainer = container
    async_contract: AsyncServiceContainer = container
    registration_contract: ServiceRegistry = container

    assert full_contract is container
    assert async_contract is container
    assert registration_contract is container
    assert isinstance(container, ServiceContainer)
    assert isinstance(container, AsyncServiceContainer)
    assert isinstance(container, ServiceRegistry)


def test_foundation_provider_satisfies_application_provider_contract() -> None:
    """Keep provider hooks attached to the application's one Container.

    The contract does not accept or create a separate service registry.
    """
    provider = ServiceProvider(Container())
    contract: ProviderContract = provider

    assert contract is provider
    assert isinstance(provider, ProviderContract)
