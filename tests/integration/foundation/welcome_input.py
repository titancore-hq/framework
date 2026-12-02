"""Define the example request body used by injection integration tests.

Pydantic retains ownership of HTTP body validation.
"""

from pydantic import BaseModel


class WelcomeInput(BaseModel):
    """Describe a client-supplied greeting recipient.

    This model is HTTP input rather than an injected service.
    """

    name: str


__all__ = ["WelcomeInput"]
