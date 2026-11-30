"""Define native asynchronous model capabilities used by AI services.

Optional LangChain integrations may implement these structural protocols.
"""

from collections.abc import AsyncIterator, Sequence
from typing import Protocol, runtime_checkable


@runtime_checkable
class AsyncModel[InputT, OutputT](Protocol):
    """Describe asynchronous model invocation and native result access.

    Implementations delegate token generation to configured model libraries.
    """

    async def ainvoke(self, model_input: InputT) -> OutputT:
        """Invoke the model without blocking the event loop.

        Args:
            model_input: Native or application-defined model input.

        Returns:
            The complete native model result.
        """
        ...

    def astream(self, model_input: InputT) -> AsyncIterator[OutputT]:
        """Stream native model events asynchronously.

        Args:
            model_input: Native or application-defined model input.

        Returns:
            An asynchronous iterator over native model events.
        """
        ...


@runtime_checkable
class EmbeddingModel(Protocol):
    """Describe the native asynchronous embedding operations.

    Provider configuration and model identifiers remain application-owned.
    """

    async def aembed_query(self, text: str) -> list[float]:
        """Embed one search query.

        Args:
            text: Query text passed to the configured embedding provider.

        Returns:
            The provider's query vector.
        """
        ...

    async def aembed_documents(
        self,
        texts: list[str],
    ) -> list[list[float]]:
        """Embed a batch of document texts.

        Args:
            texts: Documents passed to the configured embedding provider.

        Returns:
            One provider vector for each input document.
        """
        ...


@runtime_checkable
class StructuredOutputModel[InputT, OutputT](Protocol):
    """Describe model support for native schema-bound output.

    Concrete schemas and provider behavior remain owned by LangChain.
    """

    def with_structured_output(
        self,
        schema: type[OutputT],
    ) -> AsyncModel[InputT, OutputT]:
        """Return a model invocation bound to a typed output schema.

        Args:
            schema: Schema type validated by the native model integration.

        Returns:
            A model that returns the validated structured result.
        """
        ...


@runtime_checkable
class ToolBindableModel[InputT, OutputT](Protocol):
    """Describe model support for binding native tool definitions.

    Tool execution and validation remain delegated to the model integration.
    """

    def bind_tools(
        self,
        tools: Sequence[object],
    ) -> AsyncModel[InputT, OutputT]:
        """Return a model configured with the selected native tools.

        Args:
            tools: Trusted tool definitions accepted by the provider.

        Returns:
            A model that can request those tools during invocation.
        """
        ...


__all__ = [
    "AsyncModel",
    "EmbeddingModel",
    "StructuredOutputModel",
    "ToolBindableModel",
]
