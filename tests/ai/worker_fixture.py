"""Run a native LangGraph task in a Taskiq worker.

The worker opens a Titanspan application before running the graph.
"""

from os import environ
from typing import TypedDict

# The locked LangGraph release omits marker metadata for its graph module.
from langgraph.graph import (  # pyright: ignore[reportMissingTypeStubs]
    END,
    START,
    StateGraph,
)
from taskiq_redis import ListQueueBroker, RedisAsyncResultBackend

from titanspan import Application

broker = ListQueueBroker(
    environ["TITANSPAN_SMOKE_QUEUE"],
).with_result_backend(
    RedisAsyncResultBackend[str](environ["TITANSPAN_SMOKE_QUEUE"]),
)


class WorkerState(TypedDict):
    """Describe the input and output of the test workflow.

    The graph returns a short deterministic answer.
    """

    answer: str


def normalize(state: WorkerState) -> WorkerState:
    """Remove surrounding spaces from the test answer.

    Args:
        state: Current graph state.

    Returns:
        Updated graph state.
    """
    return {"answer": state["answer"].strip()}


@broker.task
async def run_workflow(answer: str) -> str:
    """Execute a graph from a serializable input.

    Args:
        answer: Test job input.

    Returns:
        The normalized answer.
    """
    async with Application():
        builder = StateGraph(WorkerState)
        # LangGraph's graph overloads expose unbound cache and command types.
        builder.add_node(  # pyright: ignore[reportUnknownMemberType]
            "normalize",
            normalize,
        )
        builder.add_edge(START, "normalize")
        builder.add_edge("normalize", END)
        graph = builder.compile()  # pyright: ignore[reportUnknownMemberType]
        state = await graph.ainvoke(  # pyright: ignore[reportUnknownMemberType]
            {"answer": answer},
        )
        return str(state["answer"])
