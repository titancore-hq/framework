"""Provide an asynchronous callable application tool.

Tool invocation must await its instance call method.
"""


class AsyncTool:
    """Return a tool argument through an asynchronous callable.

    The instance itself has no handle method.
    """

    async def __call__(self, value: str) -> str:
        """Return the supplied value.

        Args:
            value: Validated application input.

        Returns:
            The supplied text.
        """
        return value


__all__ = ["AsyncTool"]
