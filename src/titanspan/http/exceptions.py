"""Define HTTP request parsing failures.

The HTTP kernel renders malformed input as a bad request.
"""


class RequestParsingError(ValueError):
    """Signal malformed or unsupported structured input.

    Error messages describe the input boundary without echoing request data.
    """

    def __init__(self) -> None:
        """Create a safe input parsing diagnostic.

        The HTTP layer owns the corresponding status code.
        """
        super().__init__("Malformed request input.")


__all__ = ["RequestParsingError"]
