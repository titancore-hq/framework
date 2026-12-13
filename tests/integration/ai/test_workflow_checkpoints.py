"""Verify durable workflows across execution and resource lifetimes.

Native Redis checkpoints retain completed steps without a custom scheduler.
"""

from uuid import uuid4

import pytest
from tests.fixtures.report_state import ReportState

from titancore.ai import AIManager
from titancore.ai.workflows.events import emit
from titancore.cache import Repository

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


@pytest.mark.parametrize("prefix_kind", ["namespaced", "ai"])
async def test_failed_workflow_resumes_after_manager_restart(
    checkpoint_redis_url: str,
    prefix_kind: str,
) -> None:
    """Resume pending work without repeating a previously completed step.

    The Redis client pool is reused while checkpoint keys remain separate
    from disposable application cache keys.
    """
    prefix = f"durable:{uuid4().hex}" if prefix_kind == "namespaced" else "ai"
    # The fixed "ai" prefix is the case under test; a unique thread keeps
    # reruns against a persistent test service isolated from prior runs.
    thread_id = f"one:{uuid4().hex}"
    cache = Repository(checkpoint_redis_url, prefix=prefix)
    first_calls = 0
    should_fail = True

    def prepare(state: ReportState) -> ReportState:
        """Update the first field and count actual execution.

        Args:
            state: Current persisted workflow state.

        Returns:
            The next field update.
        """
        nonlocal first_calls
        first_calls += 1
        return {"value": state.get("value", 0) + 1}

    async def finish(state: ReportState) -> ReportState:
        """Fail once before completing the pending step.

        Args:
            state: State restored by the checkpoint engine.

        Returns:
            The final application result.
        """
        if should_fail:
            message = "application step failed"
            raise ValueError(message)
        return {"result": state.get("value", 0) * 2}

    manager = AIManager(cache=cache)
    workflow = (
        manager.workflow("report", ReportState)
        .step("prepare", prepare)
        .step("finish", finish)
    )
    try:
        with pytest.raises(ValueError, match="application step"):
            await workflow.run({"value": 4}, thread_id=thread_id)
        state = await workflow.state(thread_id=thread_id)
        assert state.values == {"value": 5}
        assert state.pending == ("finish",)
        await manager.close()
        await cache.put("alive", True)
        await cache.flush()
    finally:
        await manager.close()
        await cache.close()

    restored_cache = Repository(checkpoint_redis_url, prefix=prefix)
    restarted = AIManager(cache=restored_cache)
    should_fail = False
    resumed = (
        restarted.workflow("report", ReportState)
        .step("prepare", prepare)
        .step("finish", finish)
    )
    try:
        assert await resumed.resume(thread_id=thread_id) == {
            "value": 5,
            "result": 10,
        }
        assert first_calls == 1
        state = await resumed.state(thread_id=thread_id)
        assert state.pending == ()
        assert state.completed
    finally:
        await restarted.close()
        await restored_cache.close()


async def test_conditional_workflow_streams_application_events(
    checkpoint_redis_url: str,
) -> None:
    """Route through native conditional edges and stream explicit events.

    The application controls event payloads rather than exposing model state.
    """
    cache = Repository(checkpoint_redis_url, prefix=f"graph:{uuid4().hex}")
    manager = AIManager(cache=cache)

    def route(state: ReportState) -> ReportState:
        """Announce an application phase and retain input fields.

        Args:
            state: Current application state.

        Returns:
            Unchanged application fields.
        """
        emit({"phase": "routing"})
        return state

    def retrieve(state: ReportState) -> ReportState:
        """Simulate application retrieval before response construction.

        Args:
            state: Current application state.

        Returns:
            Retrieved numeric context.
        """
        emit({"phase": "retrieval"})
        return {"value": state.get("value", 0) + 1}

    def respond(state: ReportState) -> ReportState:
        """Construct the final application result.

        Args:
            state: Current application state.

        Returns:
            Result derived from the selected route.
        """
        emit({"phase": "response"})
        return {"result": state.get("value", 0) * 2}

    workflow = (
        manager.workflow("conditional", ReportState)
        .node("route", route)
        .node("retrieve", retrieve)
        .node("respond", respond)
        .start_at("route")
        .branch(
            "route",
            lambda state: "knowledge" if state.get("value") else "direct",
            {
                "knowledge": "retrieve",
                "direct": "respond",
            },
        )
        .connect("retrieve", "respond")
        .finish_at("respond")
    )
    try:
        events = [
            event
            async for event in workflow.events({"value": 4}, thread_id="events")
        ]
        assert events == [
            {"phase": "routing"},
            {"phase": "retrieval"},
            {"phase": "response"},
        ]
        assert (await workflow.state(thread_id="events")).values == {
            "value": 5,
            "result": 10,
        }
        updates = [
            item
            async for item in workflow.stream({"value": 0}, thread_id="direct")
        ]
        assert [name for name, _state in updates] == ["route", "respond"]
    finally:
        await manager.close()
        await cache.close()


async def test_retention_and_owned_thread_deletion(
    checkpoint_redis_url: str,
) -> None:
    """Delete a selected thread without flushing another application.

    Args:
        checkpoint_redis_url: Real Redis JSON and search service.
    """
    first_cache = Repository(checkpoint_redis_url, prefix=uuid4().hex)
    second_cache = Repository(checkpoint_redis_url, prefix=uuid4().hex)
    first = AIManager({"checkpoints": {"ttl_minutes": 5}}, cache=first_cache)
    second = AIManager(cache=second_cache)

    def identity(state: ReportState) -> ReportState:
        """Retain supplied application values.

        Args:
            state: Application-owned state.

        Returns:
            Unchanged state.
        """
        return state

    workflow = first.workflow("retention", ReportState).step("save", identity)
    other = second.workflow("retention", ReportState).step("save", identity)
    try:
        await workflow.run({"value": 1}, thread_id="same")
        await other.run({"value": 2}, thread_id="same")
        await workflow.forget(thread_id="same")
        assert (await workflow.state(thread_id="same")).values is None
        assert (await other.state(thread_id="same")).values == {"value": 2}
        await first_cache.put("alive", True)
        assert await first_cache.get("alive") is True
    finally:
        await first.close()
        await second.close()
        await first_cache.close()
        await second_cache.close()
