"""Expose the database service provider.

The application registers this provider with Dishka.
"""

from titanspan.database.service_provider import DatabaseProvider

__all__ = ["DatabaseProvider"]
