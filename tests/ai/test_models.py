"""Verify deterministic AI models through application composition.

The tests use public native LangChain APIs and make no network requests.
"""

import pytest
from langchain_core.embeddings import DeterministicFakeEmbedding, Embeddings
from langchain_core.language_models import BaseChatModel
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from titanspan import Application
from titanspan.ai import ModelProvider

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


async def test_native_model_resolution() -> None:
    """Resolve configured native models in the application scope.

    A chat model and embeddings stay shared for the application lifetime.
    """
    chat = FakeListChatModel(responses=["ready"])
    embeddings = DeterministicFakeEmbedding(size=8)
    provider = ModelProvider(lambda: chat, lambda: embeddings)
    async with Application(providers=(provider,)) as app:
        assert await app.services.get(BaseChatModel) is chat
        assert await app.services.get(Embeddings) is embeddings
        response = await chat.ainvoke("check")
        assert response.text == "ready"
