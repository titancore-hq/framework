"""Verify native semantic memory through scoped facade operations.

The smoke profile uses deterministic embeddings and real PostgreSQL.
"""

from os import environ
from uuid import uuid4

import pytest
from langchain_core.embeddings import DeterministicFakeEmbedding
from langgraph.store.postgres.aio import AsyncPostgresStore

from titanspan import Application
from titanspan.ai.memory import MemoryProvider
from titanspan.facades import Memory

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


async def test_persistent_memory_search_and_isolation() -> None:
    """Persist semantic records in separate application-owned namespaces.

    One user can neither overwrite nor delete the other user's record.
    """
    url = environ["TITANSPAN_SMOKE_POSTGRES"].replace(
        "postgresql:",
        "postgresql+psycopg:",
    )
    provider = MemoryProvider(
        url,
        index={
            "dims": 8,
            "embed": DeterministicFakeEmbedding(size=8),
            "fields": ["text"],
        },
    )
    owner = uuid4().hex
    other = f"{owner}_other"
    async with Application(providers=(provider,)) as app:
        store = await app.services.get(AsyncPostgresStore)
        await store.setup()
        facade = await app.services.get(Memory)
        assert facade.store is store
        first = facade.namespace("users", owner)
        second = facade.namespace("users", other)
        with pytest.raises(ValueError, match="namespace"):
            facade.namespace("users", "")
        assert await first.get("preferences") is None
        await first.put("preferences", {"text": "Python"})
        await second.put("preferences", {"text": "Rust"})
        await first.put("other", {"text": "Kotlin"})

    async with Application(providers=(provider,)) as app:
        facade = await app.services.get(Memory)
        first = facade.namespace("users", owner)
        second = facade.namespace("users", other)
        assert await first.get("preferences") == {"text": "Python"}
        matches = await first.search("Python")
        assert matches[0].key == "preferences"
        assert all(item.namespace == ("users", owner) for item in matches)
        await first.delete("preferences")
        assert await first.get("preferences") is None
        assert await second.get("preferences") == {"text": "Rust"}


async def test_memory_search_requires_a_semantic_index() -> None:
    """Report missing embedding configuration before native search.

    The store still supports key storage without a semantic index.
    """
    provider = MemoryProvider(environ["TITANSPAN_SMOKE_POSTGRES"])
    async with Application(providers=(provider,)) as app:
        facade = await app.services.get(Memory)
        memory = facade.namespace("users", uuid4().hex)
        with pytest.raises(RuntimeError, match="semantic index"):
            await memory.search("Python")
