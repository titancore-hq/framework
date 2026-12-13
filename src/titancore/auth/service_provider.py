"""Compose configured JWT authentication and application access gates.

Applications select a generic or custom account provider and hashing service.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, cast

from titancore.auth.guard import JWTGuard
from titancore.auth.jwt import JWT
from titancore.authorization.gate import Gate

# The delegated factory resolver evaluates these parameter annotations.
from titancore.config import Repository  # noqa: TC001
from titancore.container import Provider, Scope, provide
from titancore.contracts.auth import Guard  # noqa: TC001
from titancore.contracts.auth.guard import Guard as GuardContract
from titancore.contracts.auth.user_provider import UserProvider  # noqa: TC001
from titancore.contracts.authorization import Gate as GateContract
from titancore.contracts.hashing import HashManager  # noqa: TC001

if TYPE_CHECKING:
    from titancore.contracts.authorization.types import Ability


class AuthServiceProvider(Provider):
    """Provide the configured JWT guard and authorization gate.

    Application configuration selects account models and ability callbacks.
    """

    def __init__(self) -> None:
        """Expose the guard through its contract and container alias.

        Applications supply account retrieval by binding or providing the
        ``UserProvider`` contract through their own providers.
        """
        super().__init__()
        self.alias_service(JWTGuard, GuardContract)
        self.alias_service(JWTGuard, "auth")
        self.alias_service(Gate, GateContract)
        self.alias_service(Gate, "gate")

    @provide(scope=Scope.APP)
    def provide_gate(self, guard: Guard, config: Repository) -> Gate:
        """Compose access gates with configured application abilities.

        Args:
            guard: Request-scoped identity resolver.
            config: Application-owned ability declarations.

        Returns:
            The shared authorization gate.
        """
        gate = Gate(guard.user)
        abilities = config.get("auth.abilities", {})
        if not isinstance(abilities, Mapping):
            message = "Auth abilities must be a mapping."
            raise TypeError(message)
        for name, callback in cast("Mapping[str, object]", abilities).items():
            if not callable(callback):
                message = "Auth ability definitions must be callable."
                raise TypeError(message)
            gate.define(name, cast("Ability", callback))
        return gate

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
