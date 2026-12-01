"""Expose application authorization through a thin facade.

The current application owns service resolution and request context.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from titanspan.contracts.authorization.gate import Gate as GateContract
from titanspan.facades.app import App

if TYPE_CHECKING:
    from titanspan.contracts.auth.authenticatable import Authenticatable
    from titanspan.contracts.authorization.types import Ability


class Gate:
    """Forward operations to the selected application service.

    Facade calls retain application and request scope.
    """

    @classmethod
    async def manager(cls) -> GateContract:
        """Resolve the application-owned service.

        Returns:
            Configured authentication or authorization service.
        """
        app = App.scoped_application() or App.current_application()
        if app is None:
            message = "Gate service is not configured."
            raise RuntimeError(message)
        return await app.get(GateContract)

    @classmethod
    async def define(cls, ability: str, callback: Ability) -> GateContract:
        """Register an application ability.

        Args:
            ability: Public ability name.
            callback: Decision callback receiving user and supplied arguments.

        Returns:
            This gate for fluent registration.
        """
        return (await cls.manager()).define(ability, callback)

    @classmethod
    async def policy(cls, model: type, policy: object) -> GateContract:
        """Register a policy instance for one model type.

        Args:
            model: Application model type.
            policy: Object whose public methods implement abilities.

        Returns:
            This gate for fluent registration.
        """
        return (await cls.manager()).policy(model, policy)

    @classmethod
    async def for_user(cls, user: Authenticatable) -> GateContract:
        """Evaluate registered abilities for an explicit account.

        Args:
            user: Account to authorize independently of the request context.

        Returns:
            Gate sharing the registered application decisions.
        """
        return (await cls.manager()).for_user(user)

    @classmethod
    async def allows(cls, ability: str, *arguments: object) -> bool:
        """Evaluate a named ability or model policy method.

        Args:
            ability: Ability name.
            *arguments: Application values passed after the account.

        Returns:
            Whether the application explicitly allowed the action.
        """
        return await (await cls.manager()).allows(ability, *arguments)

    @classmethod
    async def denies(cls, ability: str, *arguments: object) -> bool:
        """Determine whether an ability is denied.

        Args:
            ability: Ability name.
            *arguments: Application values passed to the decision.

        Returns:
            Whether the action is denied.
        """
        return await (await cls.manager()).denies(ability, *arguments)

    @classmethod
    async def authorize(cls, ability: str, *arguments: object) -> None:
        """Require an ability for an application operation.

        Args:
            ability: Ability name.
            *arguments: Application values passed to the decision.

        Raises:
            AuthorizationError: If the action is denied.
        """
        return await (await cls.manager()).authorize(ability, *arguments)


__all__ = ["Gate"]
