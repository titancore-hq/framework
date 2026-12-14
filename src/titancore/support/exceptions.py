"""Define support callback diagnostics.

Only diagnostics raised by framework-internal callback handling live
here; utilities were removed in favor of the Python standard library.
"""


class AsyncCallbackUsageError(TypeError):
    """Report an awaitable returned through a synchronous API.

    The diagnostic names the asynchronous API for the operation.
    """

    def __init__(
        self,
        source: str,
        async_api: str = "an explicit async API",
    ) -> None:
        """Create a diagnostic pointing to the asynchronous counterpart.

        Args:
            source: Callback or operation that returned the awaitable.
            async_api: Suggested asynchronous entry point.
        """
        super().__init__(
            f"Synchronous {source} returned an awaitable; use {async_api}."
        )


__all__ = ["AsyncCallbackUsageError"]
