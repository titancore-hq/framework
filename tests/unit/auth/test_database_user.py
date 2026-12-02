"""Verify framework-owned authentication model conventions.

Applications declare columns while the framework exposes account identity.
"""

from uuid import uuid4

import pytest
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from titancore.auth.user import User

pytestmark = pytest.mark.unit


class Account(User):
    """Declare only application-owned persistence columns.

    Framework identity behavior follows configurable field names.
    """

    __tablename__ = "framework_auth_account_test"
    id: Mapped[int] = mapped_column(primary_key=True)
    password: Mapped[str] = mapped_column(String(255))


def test_auth_model_exposes_identity_and_password() -> None:
    """Adapt native mapped attributes without repeated application methods.

    Integer SQL identifiers become JWT string subjects.
    """
    account = Account(id=12, password="encoded")  # noqa: S106
    assert account.get_auth_identifier() == "12"
    assert account.get_auth_password() == "encoded"


def test_invalid_identity_and_password_attributes() -> None:
    """Reject corrupted ORM values before issuing JWTs or checking passwords.

    Construction alone does not enforce database column constraints.
    """
    account = Account(id=True, password=None)
    with pytest.raises(TypeError, match="identifiers"):
        account.get_auth_identifier()
    with pytest.raises(TypeError, match="hashes"):
        account.get_auth_password()


def test_uuid_identifier_serializes_as_a_subject() -> None:
    """Expose native UUID account keys as standard JWT text subjects.

    Model columns remain an application declaration.
    """
    identifier = uuid4()
    account = Account(id=identifier, password="encoded")  # noqa: S106
    assert account.get_auth_identifier() == str(identifier)
