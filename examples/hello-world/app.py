"""Run a small FastAPI application composed by Titanspan.

The example delegates routes to FastAPI and providers to Dishka.
"""

from example_provider import ExampleProvider
from greeting_service import GreetingService

from titanspan import Application
from titanspan.dependencies import FromDishka, inject
from titanspan.foundation.http import Kernel

application = Application()
application.register(ExampleProvider())
kernel = Kernel(application)
app = kernel.asgi


@app.get("/")
@inject
async def welcome(
    greeting: FromDishka[GreetingService],
) -> dict[str, str]:
    """Return the welcome message through a real ASGI endpoint.

    Args:
        greeting: Service resolved by Dishka for this request.

    Returns:
        A JSON welcome response.
    """
    return {"message": greeting.message()}
