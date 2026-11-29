"""Expose application HTTP integration.

FastAPI, Starlette, and HTTPX own the underlying HTTP behavior.
"""

from titanspan.http.client import HttpClientProvider

__all__ = ["HttpClientProvider"]
