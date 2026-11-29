"""Expose the client service provider.

The application registers this provider with Dishka.
"""

from titanspan.http.client.service_provider import HttpClientProvider

__all__ = ["HttpClientProvider"]
