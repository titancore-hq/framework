"""Declare an account for real schema, factory and auth integrations.

The application model owns columns; the framework owns identity behavior.
"""

from sqlalchemy import BigInteger, Boolean, String
from sqlalchemy.orm import Mapped, mapped_column

from titancore.auth import User


class MaintenanceAccount(User):
    """Use conventional account fields over the generic auth model.

    Test migrations create this model's table inside an isolated schema.
    """

    __tablename__ = "maintenance_accounts"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    email: Mapped[str] = mapped_column(String(255))
    password: Mapped[str] = mapped_column(String(255))
    active: Mapped[bool] = mapped_column(Boolean)


__all__ = ["MaintenanceAccount"]
