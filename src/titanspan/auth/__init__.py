"""Expose reusable bearer authentication integration.

Applications own account storage and access policy.
"""

from titanspan.auth.dependencies import require_user
from titanspan.auth.service import (
    AuthSettings,
    Credentials,
    LoginRecord,
    Principal,
)
from titanspan.auth.service_provider import AuthProvider

__all__ = [
    "AuthProvider",
    "AuthSettings",
    "Credentials",
    "LoginRecord",
    "Principal",
    "require_user",
]
