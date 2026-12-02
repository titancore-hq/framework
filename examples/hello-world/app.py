"""Run a small FastAPI application composed by Titancore.

The example delegates routes to FastAPI and service resolution to the
application container.
"""

from pathlib import Path

from example_service_provider import ExampleServiceProvider
from greeting_service import GreetingService

from titancore import Application
from titancore.foundation.http import Kernel, inject

application = Application(Path(__file__).resolve().parent)
application.register(ExampleServiceProvider())
kernel = Kernel(application)
app = kernel.asgi


@app.get("/")
@inject
async def welcome(
    greeting: GreetingService,
) -> dict[str, str]:
    """Return the welcome message through a real ASGI endpoint.

    Args:
        greeting: Service resolved by the application container.

    Returns:
        A JSON welcome response.
    """
    return {"message": greeting.message()}
