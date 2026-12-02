"""Evaluate application abilities and model policies.

The gate delegates decisions to application-owned callbacks.
"""

from __future__ import annotations

import inspect
from asyncio import to_thread
from typing import TYPE_CHECKING, Self, cast

from titancore.authorization.exceptions import AuthorizationError
from titancore.contracts.authorization.gate import Gate as GateContract
from titancore.support.callbacks import resolve_awaitable

if TYPE_CHECKING:
    from collections.abc import Callable

    from titancore.contracts.auth.authenticatable import Authenticatable
    from titancore.contracts.authorization.types import Ability


class Gate(GateContract):
    """Resolve authorization decisions for the current account.

    Missing abilities and unauthenticated callers are denied.
    """

    def __init__(
        self, user_resolver: Callable[[], Authenticatable | None]
    ) -> None:
        """Retain the current-user resolver.

        Args:
            user_resolver: Callable that reads the active account context.
        """
        self._user_resolver = user_resolver
        self._abilities: dict[str, Ability] = {}
        self._policies: dict[type, object] = {}

    def define(self, ability: str, callback: Ability) -> Self:
        """Register an application ability.

        Args:
            ability: Public ability name.
            callback: Decision callback receiving user and supplied arguments.

        Returns:
            This gate for fluent registration.
        """
        self._abilities[ability] = callback
        return self

    def policy(self, model: type, policy: object) -> Self:
        """Register a policy instance for one model type.

        Args:
            model: Application model type.
            policy: Object whose public methods implement abilities.

        Returns:
            This gate for fluent registration.
        """
        self._policies[model] = policy
        return self

    def for_user(self, user: Authenticatable) -> Gate:
        """Evaluate registered abilities for an explicit account.

        Args:
            user: Account to authorize independently of the request context.

        Returns:
            Gate sharing the registered application decisions.
        """
        gate = Gate(lambda: user)
        gate._abilities = self._abilities
        gate._policies = self._policies
        return gate

    async def allows(self, ability: str, *arguments: object) -> bool:
        """Evaluate a named ability or model policy method.

        Args:
            ability: Ability name.
            *arguments: Application values passed after the account.

        Returns:
            Whether the application explicitly allowed the action.
        """
        user = self._user_resolver()
        if user is None or ability.startswith("_"):
            return False
        callback = self._abilities.get(ability)
        if callback is None and arguments:
            model = arguments[0]
            policy = self._policies.get(
                model if isinstance(model, type) else type(model)
            )
            candidate = getattr(policy, ability, None)
            if callable(candidate):
                callback = cast("Ability", candidate)
                if isinstance(model, type):
                    arguments = arguments[1:]
        if callback is None:
            return False
        result = (
            callback(user, *arguments)
            if inspect.iscoroutinefunction(callback)
            else await to_thread(callback, user, *arguments)
        )
        return await resolve_awaitable(result) is True

    async def denies(self, ability: str, *arguments: object) -> bool:
        """Determine whether an ability is denied.

        Args:
            ability: Ability name.
            *arguments: Application values passed to the decision.

        Returns:
            Whether the action is denied.
        """
        return not await self.allows(ability, *arguments)

    async def authorize(self, ability: str, *arguments: object) -> None:
        """Require an ability for an application operation.

        Args:
            ability: Ability name.
            *arguments: Application values passed to the decision.

        Raises:
            AuthorizationError: If the action is denied.
        """
        if not await self.allows(ability, *arguments):
            raise AuthorizationError


__all__ = ["Gate"]
