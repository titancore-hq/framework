"""Verify vector generation delegates to the provider's real SDK.

Scripted HTTP responses keep the test independent of paid model services.
"""

from collections.abc import Callable
from typing import TYPE_CHECKING, cast

import httpx2
import pytest
from tests.fixtures.ai_provider import configuration

from titancore import Application
from titancore.ai import AIError, AIManager, AIServiceProvider, Embeddings
from titancore.cache import CacheServiceProvider
from titancore.concurrency import ConcurrencyServiceProvider
from titancore.config import Repository
from titancore.facades import AI
from titancore.foundation.bootstrap import default_bootstrappers
from titancore.logging.logger import Logger
from titancore.parallel import ParallelServiceProvider

if TYPE_CHECKING:
    from pathlib import Path

VECTOR_DIMENSIONS = 2

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


async def test_embeddings_use_shared_provider_transport(
    http_transport: Callable[
        [Callable[[httpx2.Request], httpx2.Response]], None
    ],
) -> None:
    """Return ordered vectors through the native SDK's embedding endpoint.

    Args:
        http_transport: Installer for an in-process provider transport.
    """

    def respond(request: httpx2.Request) -> httpx2.Response:
        """Return provider-shaped vectors for two source texts.

        Args:
            request: Serialized SDK request.

        Returns:
            An actual embedding protocol response.
        """
        assert request.url.path.endswith("/embeddings")
        return httpx2.Response(
            200,
            json={
                "object": "list",
                "model": "test-embedding",
                "data": [
                    {
                        "object": "embedding",
                        "index": 0,
                        "embedding": [1.0, 0.0],
                    },
                    {
                        "object": "embedding",
                        "index": 1,
                        "embedding": [0.0, 1.0],
                    },
                ],
                "usage": {"prompt_tokens": 2, "total_tokens": 2},
            },
        )

    http_transport(respond)
    settings = dict(configuration("openai"))
    settings["embeddings"] = {
        "model": "test-embedding",
        "dimensions": 2,
        "check_context_length": False,
    }
    manager = AIManager(settings)
    try:
        assert await manager.embed([]) == []
        assert await manager.embed(["first", "second"]) == [
            [1.0, 0.0],
            [0.0, 1.0],
        ]
    finally:
        await manager.close()
    with pytest.raises(AIError, match="closed"):
        await manager.embed(["late"])


@pytest.mark.parametrize("settings", [{}, {"embeddings": {"model": "test"}}])
async def test_embeddings_require_explicit_configuration(
    settings: dict[str, object], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Reject incomplete embedding configuration without a provider call.

    Args:
        settings: Missing model or credentials.
        monkeypatch: Removes any developer provider credential.
    """
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    manager = AIManager(settings)
    try:
        with pytest.raises(AIError, match="configured model and API key"):
            await manager.embed(["source"])
    finally:
        await manager.close()


async def test_embedding_failures_hide_provider_details(
    http_transport: Callable[
        [Callable[[httpx2.Request], httpx2.Response]], None
    ],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Sanitize dependency failures while preserving the error category.

    Args:
        http_transport: In-process native SDK transport.
        caplog: Captured framework log records.
    """
    http_transport(
        lambda _request: httpx2.Response(
            400,
            json={
                "error": {"message": "private-source-text", "type": "invalid"}
            },
        )
    )
    settings = dict(configuration("openai"))
    settings["embeddings"] = {"model": "test", "check_context_length": False}
    manager = AIManager(settings, logger=Logger("embeddings-test"))
    try:
        with pytest.raises(
            AIError, match="embedding generation failed"
        ) as error:
            await manager.embed(["private-source-text"])
        assert error.value.__cause__ is None
        assert "private-source-text" not in caplog.text
        assert "BadRequestError" in caplog.text
    finally:
        await manager.close()


async def test_embedding_facade_reads_environment_credentials(
    http_transport: Callable[
        [Callable[[httpx2.Request], httpx2.Response]], None
    ],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: "Path",
) -> None:
    """Use facade resolution and the provider's default dimension selection.

    Args:
        http_transport: In-process provider transport.
        monkeypatch: Provides a non-secret test credential.
        tmp_path: Isolated application root.
    """
    monkeypatch.setenv("OPENAI_API_KEY", "test-embedding-key")
    http_transport(
        lambda _request: httpx2.Response(
            200,
            json={
                "data": [{"index": 0, "embedding": [1.0]}],
                "model": "test",
                "object": "list",
                "usage": {"prompt_tokens": 1, "total_tokens": 1},
            },
        )
    )
    application = Application(tmp_path)
    application.bootstrap_with(default_bootstrappers())
    config = cast("Repository", application.make(Repository))
    config.set(
        "ai",
        {
            "embeddings": {
                "model": "test",
                "check_context_length": False,
            }
        },
    )
    application.register(
        CacheServiceProvider(),
        ConcurrencyServiceProvider(),
        ParallelServiceProvider(),
        AIServiceProvider(),
    )
    async with application:
        assert await AI.embed(["source"]) == [[1.0]]


@pytest.mark.parametrize("vector", [[1.0, 0.0], [1.0]])
async def test_typed_embedding_service_validates_native_output(
    http_transport: Callable[
        [Callable[[httpx2.Request], httpx2.Response]], None
    ],
    vector: list[float],
) -> None:
    """Validate configured dimensions without creating another provider client.

    Args:
        http_transport: Native SDK HTTP transport boundary.
        vector: Scripted provider vector with valid or invalid dimensions.
    """
    http_transport(
        lambda _request: httpx2.Response(
            200,
            json={
                "data": [{"index": 0, "embedding": vector}],
                "model": "test",
                "object": "list",
                "usage": {"prompt_tokens": 1, "total_tokens": 1},
            },
        )
    )
    settings = dict(configuration("openai"))
    settings["embeddings"] = {
        "model": "test",
        "dimensions": 2,
        "check_context_length": False,
    }
    manager = AIManager(settings)
    config = Repository({"ai": settings})
    embeddings = Embeddings(config, manager)
    assert embeddings.profile == "openai:test:2"
    try:
        if len(vector) == VECTOR_DIMENSIONS:
            assert await embeddings.embed(["source"]) == [vector]
        else:
            with pytest.raises(AIError, match="configured batch"):
                await embeddings.embed(["source"])
    finally:
        await manager.close()
