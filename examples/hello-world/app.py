"""Run a small FastAPI application composed by Titancore.

The example delegates routes to FastAPI and service resolution to the
application container.
"""

from example_provider import ExampleProvider
from greeting_service import GreetingService

from titancore import Application
from titancore.foundation.http import FromContainer, Kernel, inject

application = Application()
application.register(ExampleProvider())
kernel = Kernel(application)
app = kernel.asgi


@app.get("/")
@inject
async def welcome(
    greeting: FromContainer[GreetingService],
) -> dict[str, str]:
    """Return the welcome message through a real ASGI endpoint.

    Args:
        greeting: Service resolved by the application container.

    Returns:
        A JSON welcome response.
    """
    return {"message": greeting.message()}
