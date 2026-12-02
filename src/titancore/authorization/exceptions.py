"""Define authorization failures.

The HTTP kernel renders denied abilities as forbidden responses.
"""


class AuthorizationError(Exception):
    """Signal a denied ability without exposing policy details.

    A missing ability is denied by default.
    """

    def __init__(self) -> None:
        """Create the public authorization diagnostic.

        Policy implementation details remain private.
        """
        super().__init__("This action is unauthorized.")


__all__ = ["AuthorizationError"]
