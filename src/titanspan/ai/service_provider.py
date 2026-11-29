"""Register application-configured LangChain models.

Native model APIs handle inference, tool calls, and streaming.
"""

from collections.abc import Callable

from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel

from titanspan.container import Provider, Scope, provide


class ModelProvider(Provider):
    """Provide native chat and embedding models in application scope.

    The application selects model factories from its validated settings.
    """

    def __init__(
        self,
        chat: Callable[[], BaseChatModel],
        embeddings: Callable[[], Embeddings],
    ) -> None:
        """Record factories for the configured models.

        Args:
            chat: Factory for a native LangChain chat model.
            embeddings: Factory for a native LangChain embedding model.
        """
        super().__init__()
        self._chat = chat
        self._embeddings = embeddings

    @provide(scope=Scope.APP)
    def chat_model(self) -> BaseChatModel:
        """Create the configured chat model on first use.

        Returns:
            The native LangChain chat model.
        """
        return self._chat()

    @provide(scope=Scope.APP)
    def embedding_model(self) -> Embeddings:
        """Create the configured embedding model on first use.

        Returns:
            The native LangChain embedding model.
        """
        return self._embeddings()
