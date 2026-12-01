"""Load process and dotenv values into an application repository.

Environment values are loaded before application configuration.
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

from dotenv import dotenv_values

from titanspan.facades import Env as EnvFacade
from titanspan.support import Env

if TYPE_CHECKING:
    from titanspan.contracts import Application


class LoadEnvironmentVariables:
    """Load the application environment variables.

    Environment values are loaded before application configuration.
    """

    def bootstrap(self, app: Application) -> None:
        """Load environment variables into the repository.

        Args:
            app: Application receiving the environment repository.
        """
        values = {
            key: value
            for key, value in dotenv_values(app.environment_file_path).items()
            if value is not None
        }

        values.update(os.environ)

        environment = Env(
            {key: Env.normalize(value) for key, value in values.items()}
        )
        app.instance(Env, environment)
        app.alias(Env, "env")
        EnvFacade.set_repository(environment)
        if hasattr(app, "terminating"):
            app.terminating(
                lambda _application: EnvFacade.clear_repository(environment),
            )


__all__ = ["LoadEnvironmentVariables"]
