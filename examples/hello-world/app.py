"""Run a small FastAPI application composed by Titanspan.

The example delegates routes to FastAPI and providers to Dishka.
"""

from titanspan import Application
from titanspan.dependencies import FromDishka, Provider, Scope, inject, provide


class GreetingService:
    """Provide the greeting service used by the example route.

    The service has no infrastructure beyond its response text.
    """

    def message(self) -> str:
        """Provide the application welcome text.

        Returns:
            A short welcome message.
        """
        return "Hello, Titanspan"


class ExampleProvider(Provider):
    """Register the greeting service with Dishka.

    Dishka owns provider resolution and application-scoped instances.
    """

    @provide(scope=Scope.APP)
    def greeting_service(self) -> GreetingService:
        """Construct the application-scoped greeting service.

        Returns:
            The service injected into the welcome route.
        """
        return GreetingService()


application = Application(providers=(ExampleProvider(),))
app = application.asgi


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
