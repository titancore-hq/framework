"""Describe application authorization operations.

The contract keeps application code independent of the concrete service.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, Self

if TYPE_CHECKING:
    from titanspan.contracts.auth.authenticatable import Authenticatable
    from titanspan.contracts.authorization.types import Ability


class Gate(Protocol):
    """Expose the supported authorization API.

    Application providers own concrete service composition.
    """

    def define(self, ability: str, callback: Ability) -> Self:
        """Register an application ability.

        Args:
            ability: Public ability name.
            callback: Decision callback receiving user and supplied arguments.

        Returns:
            This gate for fluent registration.
        """
        ...

    def policy(self, model: type, policy: object) -> Self:
        """Register a policy instance for one model type.

        Args:
            model: Application model type.
            policy: Object whose public methods implement abilities.

        Returns:
            This gate for fluent registration.
        """
        ...

    def for_user(self, user: Authenticatable) -> Gate:
        """Evaluate registered abilities for an explicit account.

        Args:
            user: Account to authorize independently of the request context.

        Returns:
            Gate sharing the registered application decisions.
        """
        ...

    async def allows(self, ability: str, *arguments: object) -> bool:
        """Evaluate a named ability or model policy method.

        Args:
            ability: Ability name.
            *arguments: Application values passed after the account.

        Returns:
            Whether the application explicitly allowed the action.
        """
        ...

    async def denies(self, ability: str, *arguments: object) -> bool:
        """Determine whether an ability is denied.

        Args:
            ability: Ability name.
            *arguments: Application values passed to the decision.

        Returns:
            Whether the action is denied.
        """
        ...

    async def authorize(self, ability: str, *arguments: object) -> None:
        """Require an ability for an application operation.

        Args:
            ability: Ability name.
            *arguments: Application values passed to the decision.

        Raises:
            AuthorizationError: If the action is denied.
        """
        ...


__all__ = ["Gate"]
