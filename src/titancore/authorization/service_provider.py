"""Compose application authorization through the active guard.

Ability and policy decisions remain application callbacks.
"""

from titancore.authorization.gate import Gate
from titancore.container import Provider, Scope, provide
from titancore.contracts.auth import Guard
from titancore.contracts.authorization.gate import Gate as GateContract


class AuthorizationServiceProvider(Provider):
    """Provide one application-owned authorization gate.

    User resolution follows the current authentication context.
    """

    def __init__(self) -> None:
        """Register public gate aliases.

        The application container owns service lifetime.
        """
        super().__init__()
        self.alias_service(Gate, GateContract)
        self.alias_service(Gate, "gate")

    @provide(scope=Scope.APP)
    def provide_gate(self, guard: Guard) -> Gate:
        """Build a gate that follows the request account.

        Args:
            guard: Application authentication guard.

        Returns:
            Application-owned authorization gate.
        """
        return Gate(guard.user)


__all__ = ["AuthorizationServiceProvider"]
