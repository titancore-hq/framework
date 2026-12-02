"""Declare the example application's controller route.

The HTTP kernel discovers this file within the application root.
"""

from welcome_controller import WelcomeController

from titancore.facades import Route

Route.get("/welcome", (WelcomeController, "show"))
