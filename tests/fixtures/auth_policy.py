"""Provide a model policy for authorization tests.

The policy returns explicit booleans and supports async decisions.
"""

from tests.fixtures.auth_user import AuthUser


class AuthPolicy:
    """Authorize ownership and administrative operations.

    The model fixture is another account.
    """

    def update(self, user: AuthUser, account: AuthUser) -> bool:
        """Allow account owners to update their record.

        Args:
            user: Authenticated account.
            account: Account being updated.

        Returns:
            Whether the account owns this record.
        """
        return user.identifier == account.identifier

    async def create(self, user: AuthUser) -> bool:
        """Allow administrators to create accounts.

        Args:
            user: Authenticated account.

        Returns:
            Whether the account is an administrator.
        """
        return user.admin
