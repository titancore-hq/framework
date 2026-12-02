"""Construct supported model adapters over one application HTTP pool.

Provider SDKs own protocol conversion, streaming, and request retries.
"""

import os
from collections.abc import Mapping, Sequence

from httpx2 import AsyncClient, Limits
from langchain_anthropic import ChatAnthropic
from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from pydantic import SecretStr

from titancore.ai.exceptions import CLOSED_MESSAGE, AIError
from titancore.config import Repository
from titancore.support import Env


class Factory:
    """Create native model clients while retaining transport ownership.

    Native adapters remain private to the AI execution integration.
    """

    def __init__(
        self,
        configuration: Mapping[str, object] | None = None,
        environment: Env | None = None,
    ) -> None:
        """Read AI configuration without opening connections.

        Args:
            configuration: AI provider settings owned by the application.
            environment: Loaded environment repository or process defaults.
        """
        self._config = Repository(configuration)
        self._environment = (
            environment if environment is not None else Env(os.environ)
        )
        self._limit = self._config.integer("concurrency", 16)
        if self._limit < 1:
            message = "AI concurrency must be a positive integer."
            raise AIError(message)
        self._http: AsyncClient | None = None
        self._closed = False

    @property
    def limit(self) -> int:
        """Read the configured processing and HTTP pool capacity.

        Returns:
            Positive maximum batch size and model connection count.
        """
        return self._limit

    def make(self, provider: str | None, model: str | None) -> BaseChatModel:
        """Create a supported native model adapter for one execution.

        Args:
            provider: Provider override or the configured default.
            model: Model override or the configured provider model.

        Returns:
            A model borrowing the application HTTP connection pool.
        """
        if self._closed:
            raise AIError(CLOSED_MESSAGE)
        selected = (
            self._config.string("default", "openai")
            if provider is None
            else provider
        )
        if selected not in {"openai", "anthropic"}:
            message = "AI providers must be openai or anthropic."
            raise AIError(message)
        path = f"providers.{selected}"
        model_name = (
            self._config.string(f"{path}.model", "") if model is None else model
        )
        key = self._api_key(selected)
        if not model_name or not key:
            message = "AI providers require a configured model and API key."
            raise AIError(message)
        base_url = self._config.string(f"{path}.base_url", "") or None
        retries = self._config.integer(f"{path}.retries", 2)
        max_tokens = (
            self._config.integer(f"{path}.max_tokens")
            if self._config.has(f"{path}.max_tokens")
            else None
        )
        if selected == "openai":
            native = ChatOpenAI(
                model=model_name,
                api_key=SecretStr(key),
                base_url=base_url,
                max_retries=retries,
                http_async_client=self._client(),
            )
        else:
            native = ChatAnthropic(
                model_name=model_name,
                api_key=SecretStr(key),
                base_url=base_url,
                max_retries=retries,
                http_async_client=self._client(),
                timeout=None,
                stop=None,
            )
        # Unset token budgets must retain the provider's native profile default.
        if max_tokens is not None:
            native.max_tokens = max_tokens
        return native

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Generate vectors through the native OpenAI embedding adapter.

        Args:
            texts: Ordered source texts within the provider's input limits.

        Returns:
            Vectors aligned with their input positions.
        """
        if not texts:
            return []
        model = self._config.string("embeddings.model", "")
        key = self._api_key("openai")
        if not model or not key:
            message = "Embeddings require a configured model and API key."
            raise AIError(message)
        native = OpenAIEmbeddings(
            model=model,
            api_key=SecretStr(key),
            dimensions=(
                self._config.integer("embeddings.dimensions")
                if self._config.has("embeddings.dimensions")
                else None
            ),
            base_url=self._config.string("providers.openai.base_url", "")
            or None,
            max_retries=self._config.integer("providers.openai.retries", 2),
            check_embedding_ctx_length=self._config.boolean(
                "embeddings.check_context_length", True
            ),
            http_async_client=self._client(),
        )
        return await native.aembed_documents(list(texts))

    def _api_key(self, provider: str) -> str:
        """Read provider credentials without evaluating unused defaults.

        Args:
            provider: Configured provider name.

        Returns:
            The configured key or loaded environment value.
        """
        path = f"providers.{provider}.api_key"
        if self._config.has(path):
            return self._config.string(path)
        return self._environment.string(f"{provider.upper()}_API_KEY", "")

    def _client(self) -> AsyncClient:
        """Lazily create the shared bounded HTTP transport.

        Returns:
            The application-owned transport borrowed by provider SDKs.
        """
        if self._closed:
            raise AIError(CLOSED_MESSAGE)
        if self._http is None:
            self._http = AsyncClient(
                timeout=self._config.integer("timeout", 60),
                limits=Limits(
                    max_connections=self._limit,
                    max_keepalive_connections=self._limit,
                ),
            )
        return self._http

    async def close(self) -> None:
        """Close the shared HTTP pool once.

        Native adapters borrow this client and do not own its lifecycle.
        """
        if self._closed:
            return
        self._closed = True
        if self._http is not None:
            await self._http.aclose()


__all__: list[str] = []
