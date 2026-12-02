"""Compose JWT authentication through application-owned services.

Applications register their account provider and hashing module explicitly.
"""

from collections.abc import Mapping
from typing import cast

from titancore.auth.guard import JWTGuard
from titancore.auth.jwt import JWT
from titancore.config import Repository
from titancore.container import Provider, Scope, provide
from titancore.contracts.auth.guard import Guard as GuardContract
from titancore.contracts.auth.user_provider import UserProvider
from titancore.contracts.hashing import HashManager


class AuthServiceProvider(Provider):
    """Provide the configured JWT guard.

    Account retrieval remains an application-owned contract.
    """

    def __init__(self) -> None:
        """Expose the guard through its contract and container alias.

        The container creates the guard once per application.
        """
        super().__init__()
        self.alias_service(JWTGuard, GuardContract)
        self.alias_service(JWTGuard, "auth")

    @provide(scope=Scope.APP)
    def provide_guard(
        self, config: Repository, users: UserProvider, hashing: HashManager
    ) -> JWTGuard:
        """Build the configured JWT guard.

        Args:
            config: Application configuration.
            users: Account retrieval provider.
            hashing: Configured password hashing service.

        Returns:
            Application-owned JWT guard.
        """
        values = config.get("auth.jwt", {})
        if not isinstance(values, Mapping):
            message = "JWT configuration must be a mapping."
            raise TypeError(message)
        return JWTGuard(
            JWT(cast("Mapping[str, object]", values)), users, hashing
        )


__all__ = ["AuthServiceProvider"]
