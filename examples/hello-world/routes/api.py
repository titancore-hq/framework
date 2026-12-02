"""Declare example API function and controller actions.

The HTTP kernel discovers this file within the application root.
"""

from greeting_service import GreetingService
from welcome_controller import WelcomeController

from titancore.facades import Route
from titancore.foundation.http import inject


@inject
async def welcome(service: GreetingService) -> dict[str, str]:
    """Return the greeting from an injected application service.

    Args:
        service: Greeting service resolved by the application container.

    Returns:
        The public welcome response.
    """
    return {"message": service.message()}


Route.get("/", welcome)
Route.get("/welcome", (WelcomeController, "show"))

__all__: list[str] = []
