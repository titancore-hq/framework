"""Define framework HTTP failures over the host boundary.

The HTTP kernel renders malformed input as a bad request.
"""

from starlette.exceptions import HTTPException as BaseHttpException


class HttpException(BaseHttpException):
    """Represent an expected HTTP status through the framework boundary.

    The host retains response rendering and header handling.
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


__all__ = ["HttpException", "RequestParsingError"]
