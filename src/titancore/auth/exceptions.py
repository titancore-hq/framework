"""Define authentication failures.

HTTP rendering belongs to the HTTP integration boundary.
"""


class AuthenticationError(Exception):
    """Signal failed account or bearer token authentication.

    Callers receive a generic message that exposes no account details.
    """

    def __init__(self) -> None:
        """Create the public authentication diagnostic.

        Token decoder details remain private to the cause chain.
        """
        super().__init__("Unauthenticated.")


__all__ = ["AuthenticationError"]
