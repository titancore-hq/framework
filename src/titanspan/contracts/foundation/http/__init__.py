"""Expose contracts for foundation HTTP composition.

HTTP implementations depend on these contracts rather than applications.
"""

from titanspan.contracts.foundation.http.application_host import ApplicationHost

__all__ = ["ApplicationHost"]
