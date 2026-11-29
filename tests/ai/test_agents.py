"""Exercise first-class agents through the application container.

Deterministic LangChain models keep execution local.
"""

from asyncio import gather
from collections.abc import Callable, Sequence
from os import environ
from typing import Any, TypedDict

import pytest
from dishka.exceptions import NoFactoryError
from langchain.agents import AgentState
from langchain_core.language_models import BaseChatModel, LanguageModelInput
from langchain_core.language_models.fake_chat_models import (
    FakeListChatModel,
    FakeMessagesListChatModel,
)
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    ToolMessage,
)
from langchain_core.runnables import Runnable
from langchain_core.tools import BaseTool
from langgraph.checkpoint.redis.aio import AsyncRedisSaver

# LangGraph's graph module exposes inline types without a stub marker.
from langgraph.graph import (  # pyright: ignore[reportMissingTypeStubs]
    END,
    START,
    StateGraph,
)
from langgraph.prebuilt.tool_node import ToolRuntime
from langgraph.store.postgres.aio import AsyncPostgresStore
from langgraph.types import Command, interrupt
from psycopg_pool import AsyncConnectionPool
from pydantic import BaseModel, PostgresDsn, RedisDsn

from titanspan.agents import Agent, AgentContext, AgentProvider
from titanspan.ai.memory import MemoryProvider
from titanspan.config.application import CacheConfig
from titanspan.facades import Agent as AgentFacade
from titanspan.foundation import Application, ApplicationSettings, bootstrap
from titanspan.tools import tool
from titanspan.workflows import CheckpointProvider

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


class ResearchAgent(Agent):
    """Answer research questions with the configured model.

    The application controls instructions and available tools.
    """

    instructions = "Use available evidence."


async def test_agent_declaration_and_facade() -> None:
    """Invoke and stream through the public API.

    Preserve the native state and message types.
    """
    model = FakeListChatModel(responses=["verified"])
    app = bootstrap()

    app.instance(BaseChatModel, model)
    async with app, app.scope():
        result = await AgentFacade.run(ResearchAgent, "Research")
        assert result["messages"][-1].content == "verified"
        states = [state async for state in ResearchAgent.stream("Research")]
        assert states[-1]["messages"][-1].content == "verified"


class ToolModel(FakeMessagesListChatModel):
    """Emit predetermined tool calls without accessing a model service.

    LangChain owns tool binding and execution for the test graph.
    """

    def bind_tools(
        self,
        tools: Sequence[dict[str, Any] | type | Callable[..., Any] | BaseTool],
        *,
        tool_choice: str | None = None,
        **_kwargs: object,
    ) -> Runnable[LanguageModelInput, AIMessage]:
        """Return the deterministic model as a native runnable.

        The fixture already encodes the expected tool name and arguments.
        """
        assert tools
        assert tool_choice != "none"
        return self


@tool
async def remember(
    runtime: ToolRuntime[AgentContext, AgentState[object]],
) -> str:
    """Store a value in the trusted identity namespace.

    The tool consumes context injected by LangGraph.
    """
    store = runtime.store
    namespace = runtime.context.memory_namespace
    assert store is not None
    assert namespace is not None
    await store.aput(namespace, "seen", {"owner": runtime.context.user_id})
    return "saved"


class PersistentAgent(ResearchAgent):
    """Enable memory and conversation state for one declaration.

    The application must authorize the user and thread before execution.
    """

    tools = (remember,)
    memory = True
    checkpointing = True


def _tool_model() -> BaseChatModel:
    """Create a model that calls the native memory tool.

    Each invocation consumes two scripted messages.
    """
    messages: list[BaseMessage] = []
    for turn in range(3):
        messages.extend(
            (
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "remember",
                            "args": {},
                            "id": f"remember-{turn}",
                        },
                    ],
                ),
                AIMessage(content="Complete"),
            )
        )
    return ToolModel(responses=messages)


@tool
def request_review() -> str:
    """Pause while the application collects a review.

    The native graph resumes the tool with the supplied reply.
    """
    return str(interrupt("Review required"))


class ReviewAgent(ResearchAgent):
    """Pause a conversation for an application-authorized reply.

    The checkpoint saver keeps the interrupted agent state.
    """

    checkpointing = True
    tools = (request_review,)
    model = ToolModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "request_review",
                        "args": {},
                        "id": "review-local",
                    },
                ],
            ),
            AIMessage(content="Approved"),
        ]
    )


async def test_checkpoint_threads_and_memory_are_isolated() -> None:
    """Exercise native PostgreSQL memory and Redis checkpoints.

    Each call preserves state only within its authorized agent thread.
    """
    settings = ApplicationSettings(
        cache=CacheConfig(url=RedisDsn(environ["TITANSPAN_SMOKE_CACHE"])),
    )
    app = bootstrap(
        settings,
        providers=(
            MemoryProvider(PostgresDsn(environ["TITANSPAN_SMOKE_POSTGRES"])),
            CheckpointProvider(
                RedisDsn(environ["TITANSPAN_SMOKE_CHECKPOINTS"])
            ),
        ),
    )
    app.instance(BaseChatModel, _tool_model())
    async with app:
        memory = await app.make(AsyncPostgresStore)
        await memory.setup()
        saver = await app.make(AsyncRedisSaver)
        await saver.asetup()
        async with app.scope():
            first = await PersistentAgent.run(
                [HumanMessage(content="First")],
                user_id="one.example",
                thread_id="same",
            )
            resumed = await PersistentAgent.run(
                "Second", user_id="one.example", thread_id="same"
            )
            other = await PersistentAgent.run(
                "Other", user_id="two", thread_id="same"
            )
            assert len(resumed["messages"]) > len(first["messages"])
            assert [
                message.content
                for message in other["messages"]
                if isinstance(message, HumanMessage)
            ] == ["Other"]
            assert any(isinstance(m, ToolMessage) for m in first["messages"])
            paused = await ReviewAgent.run(
                "Review", user_id="trusted", thread_id="approval"
            )
            assert "__interrupt__" in paused
            finished = await ReviewAgent.run(
                Command(resume="yes"), user_id="trusted", thread_id="approval"
            )
            assert finished["messages"][-1].content == "Approved"
        items = await memory.asearch(("agents",))
        owners = {item.value["owner"] for item in items}
        assert owners == {"one.example", "two"}
        assert len({item.namespace for item in items}) == len(owners)
        pool = memory.conn
        assert isinstance(pool, AsyncConnectionPool)
        assert not pool.closed
    assert pool.closed


async def test_persistent_execution_requires_trusted_identifiers() -> None:
    """Fail before accessing infrastructure if identifiers are missing.

    Only agents with checkpointing accept a conversation thread ID.
    """
    with pytest.raises(ValueError, match="authorized user ID"):
        await PersistentAgent.run("Read", thread_id="thread")
    with pytest.raises(ValueError, match="thread ID"):
        await PersistentAgent.run("Read", user_id="trusted")
    with pytest.raises(ValueError, match="thread ID"):
        await ResearchAgent.run("Read", thread_id="thread")


class WorkflowState(TypedDict):
    """Carry application state between native workflow nodes.

    Each execution owns its question and answer.
    """

    question: str
    answer: object


async def test_agent_nodes_resolve_isolated_execution_scopes() -> None:
    """Run an agent from a native workflow node in parallel executions.

    Open an application scope within each graph task.
    """
    app = Application(providers=(AgentProvider(),))

    class OverrideAgent(ResearchAgent):
        """Select a local model explicitly.

        Explicit model selection needs no default model registration.
        """

        model = FakeListChatModel(responses=["answer"])

    async def answer(state: WorkflowState) -> dict[str, object]:
        """Run one agent in the scope owned by the graph task.

        Return the final native message content.
        """
        async with app.scope():
            result = await OverrideAgent.run(state["question"])
            assert result["messages"][0].content == state["question"]
            return {"answer": result["messages"][-1].content}

    builder = StateGraph(WorkflowState)
    # LangGraph leaves several input and state overloads partially typed.
    builder.add_node(  # pyright: ignore[reportUnknownMemberType]
        "answer", answer
    )
    builder.add_edge(START, "answer")
    builder.add_edge("answer", END)
    graph = builder.compile()  # pyright: ignore[reportUnknownMemberType]
    async with app:
        native = await AgentFacade.native(OverrideAgent)
        assert native.nodes
        # Each graph task opens and closes its own application scope.
        results = await gather(
            graph.ainvoke(  # pyright: ignore[reportUnknownMemberType]
                {"question": "first", "answer": None}
            ),
            graph.ainvoke(  # pyright: ignore[reportUnknownMemberType]
                {"question": "second", "answer": None}
            ),
        )
    assert [result["answer"] for result in results] == ["answer", "answer"]


class Summary(BaseModel):
    """Describe the native response schema.

    The result preserves the validated schema instance.
    """

    answer: str


class StructuredAgent(ResearchAgent):
    """Select native structured output.

    LangChain validates the supplied response.
    """

    response_format = Summary


async def test_native_structured_output_and_failure_logging(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Preserve the structured response and omit private input from logs.

    A missing model registration produces an execution failure.
    """
    app = bootstrap()
    app.instance(
        BaseChatModel,
        ToolModel(
            responses=[
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "Summary",
                            "args": {"answer": "ready"},
                            "id": "local",
                        },
                    ],
                ),
            ]
        ),
    )
    async with app:
        state = await StructuredAgent.run("private question")
        assert state.get("structured_response") == Summary(answer="ready")

    async with bootstrap():
        with pytest.raises(NoFactoryError):
            await ResearchAgent.run("private question")
    assert "agent.failed" in caplog.text
    assert "private question" not in caplog.text
