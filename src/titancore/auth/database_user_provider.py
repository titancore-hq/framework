"""Resolve configured account models through the existing database service.

Only trusted configured fields participate in credential queries.
"""

from collections.abc import Callable, Mapping
from typing import cast

from titancore.auth.user import User
from titancore.config import Repository
from titancore.contracts.auth import UserProvider as UserProviderContract
from titancore.contracts.database import Database as DatabaseContract
from titancore.contracts.database import DatabaseSession
from titancore.database.query import Query


class DatabaseUserProvider(UserProviderContract):
    """Retrieve eligible accounts without duplicating password validation.

    The configured model and eligibility conditions remain application policy.
    """

    def __init__(self, database: DatabaseContract, config: Repository) -> None:
        """Read trusted account configuration once per application.

        Args:
            database: Existing PostgreSQL lifecycle owner.
            config: Bootstrapped application settings.
        """
        model = config.get("auth.providers.users.model")
        if not isinstance(model, type) or not issubclass(model, User):
            message = "The auth model must extend titancore.auth.User."
            raise TypeError(message)
        self._model = model
        self._database = database
        self._fields = config.list(
            "auth.providers.users.credentials", ["email"]
        )
        conditions = config.get("auth.providers.users.conditions", {})
        if not isinstance(conditions, Mapping):
            message = "Account eligibility conditions must be a mapping."
            raise TypeError(message)
        self._conditions = cast("Mapping[str, object]", conditions)

    def _query(self, session: DatabaseSession) -> Query[User]:
        """Apply trusted eligibility conditions before any account lookup.

        Args:
            session: Current unit of work.

        Returns:
            A query scoped to eligible application accounts.
        """
        query = session.query(self._model)
        for field, value in self._conditions.items():
            query.where(field, value)
        return query

    async def retrieve_by_id(self, identifier: str) -> User | None:
        """Resolve the eligible account identified by a JWT subject.

        Args:
            identifier: Server-issued account identifier.

        Returns:
            An eligible account or None.
        """
        column = self._model.__table__.c[self._model.auth_identifier_name]
        converter = cast("Callable[[str], object]", column.type.python_type)
        try:
            value = converter(identifier)
        except (TypeError, ValueError):
            return None
        async with self._database.session() as session:
            return (
                await self._query(session)
                .where(self._model.auth_identifier_name, value)
                .first()
            )

    async def retrieve_by_credentials(
        self, credentials: Mapping[str, object]
    ) -> User | None:
        """Match allowed credential fields and ignore password material.

        Args:
            credentials: Login fields submitted to the guard.

        Returns:
            An eligible matching account or None.
        """
        fields = {
            key: value
            for key, value in credentials.items()
            if "password" not in key
        }
        if not fields or any(key not in self._fields for key in fields):
            return None
        for field, value in fields.items():
            kind = self._model.__table__.c[field].type.python_type
            if not isinstance(value, kind) or (
                isinstance(value, bool) and kind is not bool
            ):
                return None
        async with self._database.session() as session:
            query = self._query(session)
            for key, value in fields.items():
                query.where(key, value)
            return await query.first()


__all__ = ["DatabaseUserProvider"]
