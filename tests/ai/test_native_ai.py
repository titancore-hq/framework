"""Exercise the optional AI profile with native infrastructure.

Run this file through the Docker-backed AI smoke target.
"""

import os
import shutil
import signal
import sys
from pathlib import Path
from typing import TYPE_CHECKING, NotRequired, TypedDict
from uuid import uuid4

import anyio
import pytest
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_postgres import PGEngine, PGVectorStore
from langgraph.checkpoint.redis.aio import AsyncRedisSaver

# The locked LangGraph release omits marker metadata for its graph module.
from langgraph.graph import (  # pyright: ignore[reportMissingTypeStubs]
    END,
    START,
    StateGraph,
)
from langgraph.store.postgres.aio import AsyncPostgresStore
from langgraph.types import Command, interrupt
from pydantic import PostgresDsn, RedisDsn
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine
from taskiq_redis import ListQueueBroker
from worker_fixture import broker, run_workflow

from titanspan import Application
from titanspan.ai import ModelProvider
from titanspan.ai.memory import MemoryProvider
from titanspan.cache import CacheProvider
from titanspan.database import DatabaseProvider
from titanspan.queue import QueueProvider
from titanspan.tools import MCPProvider, RetrievalProvider
from titanspan.workflows import CheckpointProvider

if TYPE_CHECKING:
    from langchain_core.runnables import RunnableConfig

pytestmark = [pytest.mark.anyio, pytest.mark.integration]


class ReviewState(TypedDict):
    """Describe the state of an application-owned test graph.

    The graph pauses for a review before recording the answer.
    """

    question: str
    answer: NotRequired[str]


async def review(state: ReviewState) -> dict[str, str]:
    """Pause for a decision and return it as the local model response.

    Args:
        state: Current checkpointed state.

    Returns:
        The deterministic model response.
    """
    decision: object = interrupt(state["question"])
    model = FakeListChatModel(responses=[str(decision)])
    return {"answer": (await model.ainvoke(state["question"])).text}


async def test_workflow_checkpoint_and_memory() -> None:
    """Run a native workflow with a checkpoint and a memory store.

    Restart the dedicated checkpoint server before resuming the workflow.
    """
    postgres = os.environ["TITANSPAN_SMOKE_POSTGRES"]
    cache_url = os.environ["TITANSPAN_SMOKE_CACHE"]
    checkpoint_url = RedisDsn(os.environ["TITANSPAN_SMOKE_CHECKPOINTS"])
    providers = (
        CacheProvider(cache_url),
        CheckpointProvider(checkpoint_url),
        MemoryProvider(PostgresDsn(postgres)),
    )
    # Locked graph overloads leave internal cache and command types generic.
    builder = StateGraph(ReviewState)
    builder.add_node(  # pyright: ignore[reportUnknownMemberType]
        "review",
        review,
    )
    builder.add_edge(START, "review")
    builder.add_edge("review", END)
    owner = ("users", uuid4().hex)
    other = ("users", uuid4().hex)
    config: RunnableConfig = {
        "configurable": {"thread_id": f"{owner[1]}:example"},
    }

    async with Application(providers=providers) as app:
        memory = await app.services.get(AsyncPostgresStore)
        await memory.setup()
        await memory.aput(owner, "preferences", {"theme": "dark"})
        assert await memory.aget(other, "preferences") is None

        saver = await app.services.get(AsyncRedisSaver)
        await saver.asetup()
        graph = builder.compile(  # pyright: ignore[reportUnknownMemberType]
            checkpointer=saver,
            store=memory,
        )
        state = await graph.ainvoke(  # pyright: ignore[reportUnknownMemberType]
            {"question": "Approve?"},
            config,
        )
        assert state["__interrupt__"]
        other_config: RunnableConfig = {
            "configurable": {"thread_id": f"{other[1]}:example"},
        }
        assert not (await graph.aget_state(other_config)).values

        cache = await app.services.get(Redis)
        await cache.set("temporary", "value")
        await cache.flushall()  # pyright: ignore[reportUnknownMemberType]
        assert await cache.get("temporary") is None
        assert (await graph.aget_state(config)).values

    # Use the project created by the smoke runner and preserve its volume.
    project = os.environ["TITANSPAN_SMOKE_COMPOSE_PROJECT"]
    docker = shutil.which("docker")
    assert docker is not None
    compose = [
        docker,
        "compose",
        "--project-name",
        project,
        "-f",
        "tests/ai/compose.yaml",
    ]
    with anyio.fail_after(45):
        await anyio.run_process([*compose, "restart", "checkpoints"])
        await anyio.run_process([*compose, "up", "-d", "--wait", "checkpoints"])
        endpoint = await anyio.run_process(
            [*compose, "port", "checkpoints", "6379"],
        )
    # Docker can assign a different host port when a service restarts.
    restarted_url = RedisDsn(f"redis://{endpoint.stdout.decode().strip()}")
    restarted = (CacheProvider(cache_url), CheckpointProvider(restarted_url))
    async with Application(providers=restarted) as app:
        saver = await app.services.get(AsyncRedisSaver)
        graph = builder.compile(  # pyright: ignore[reportUnknownMemberType]
            checkpointer=saver,
        )
        state = await graph.ainvoke(  # pyright: ignore[reportUnknownMemberType]
            Command(resume="Approved"),
            config,
        )
        assert state["answer"] == "Approved"


async def test_native_retrieval() -> None:
    """Retrieve a stored document through the shared database pool.

    Use deterministic embeddings in place of a hosted model.
    """
    postgres = os.environ["TITANSPAN_SMOKE_POSTGRES"]
    database_url = postgres.replace("postgresql:", "postgresql+asyncpg:")
    table = f"smoke_{uuid4().hex}"
    providers = (
        DatabaseProvider(database_url),
        ModelProvider(
            lambda: FakeListChatModel(responses=["ready"]),
            lambda: DeterministicFakeEmbedding(size=8),
        ),
        RetrievalProvider(table),
    )
    async with Application(providers=providers) as app:
        engine = await app.services.get(AsyncEngine)
        await PGEngine.from_engine(engine).ainit_vectorstore_table(
            table,
            vector_size=8,
        )
        vector = await app.services.get(PGVectorStore)
        content = "Titanspan uses native services."
        # The native vector API leaves optional keyword arguments untyped.
        await vector.aadd_texts(  # pyright: ignore[reportUnknownMemberType]
            [content],
        )
        retriever = vector.as_retriever()
        documents = await retriever.ainvoke(content)
        assert documents[0].page_content == content


async def test_local_mcp_tool() -> None:
    """Discover and call a tool over a trusted local MCP connection.

    The adapter owns subprocess and session management.
    """
    path = Path(__file__).with_name("mcp_fixture.py")
    provider = MCPProvider(
        {
            "local": {
                "transport": "stdio",
                "command": sys.executable,
                "args": [str(path)],
            },
        }
    )
    async with Application(providers=(provider,)) as app:
        client = await app.services.get(MultiServerMCPClient)
        tools = await client.get_tools()
        assert len(tools) == 1
        assert "Hello, Titanspan" in str(
            await tools[0].ainvoke({"name": "Titanspan"}),
        )


async def test_checkpoint_rejects_redis_database_alias() -> None:
    """Reject checkpoint URLs that use another database on the cache server.

    Redis can clear all logical databases on one server at once.
    """
    url = os.environ["TITANSPAN_SMOKE_CACHE"]
    providers = (
        CacheProvider(f"{url}/0"),
        CheckpointProvider(RedisDsn(f"{url}/1")),
    )
    async with Application(providers=providers) as app:
        with pytest.raises(ValueError, match="require a separate Redis"):
            await app.services.get(AsyncRedisSaver)


async def test_checkpoint_requires_server_identity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Fail closed if a Redis connection omits its server identity.

    The saver must not initialize without an isolation check.
    """

    async def info_without_identity(
        client: Redis,
        section: str,
    ) -> dict[str, object]:
        """Return the response of a Redis proxy that omits server identity.

        Args:
            client: Redis connection under test.
            section: Requested INFO section.

        Returns:
            A response without the process identifier.
        """
        assert client is not None
        assert section == "server"
        return {}

    monkeypatch.setattr(Redis, "info", info_without_identity)
    providers = (
        CacheProvider(os.environ["TITANSPAN_SMOKE_CACHE"]),
        CheckpointProvider(RedisDsn(os.environ["TITANSPAN_SMOKE_CHECKPOINTS"])),
    )
    async with Application(providers=providers) as app:
        with pytest.raises(RuntimeError, match="must report a run_id"):
            await app.services.get(AsyncRedisSaver)


async def test_worker_executes_application_workflow() -> None:
    """Submit serializable input through the application broker.

    Verify a separate Taskiq process executes the native graph.
    """
    directory = Path(__file__).parent

    # The worker loads the trusted fixture using the same interpreter.
    command = [
        sys.executable,
        "-m",
        "taskiq",
        "worker",
        "worker_fixture:broker",
        "--workers",
        "1",
    ]
    async with await anyio.open_process(
        command,
        cwd=directory,
        stdout=None,
        stderr=None,
        start_new_session=True,
    ) as worker:
        try:
            async with Application(providers=(QueueProvider(broker),)) as app:
                assert await app.services.get(ListQueueBroker) is broker
                task = await run_workflow.kiq(" approved ")
                result = await task.wait_result(timeout=20)
                assert not result.is_err, result.error
                assert result.return_value == "approved"
        finally:
            # The CLI owns a child process. Stop the disposable process
            # group if the worker does not respond to graceful termination.
            worker.terminate()
            with anyio.move_on_after(5) as shutdown:
                await worker.wait()
            if shutdown.cancel_called:
                os.killpg(worker.pid, signal.SIGKILL)
                await worker.wait()
