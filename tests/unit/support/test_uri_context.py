"""Verify URI helpers use the canonical application execution context.

Route and response services must not use a second independent context.
"""

import pytest

from titanspan.support import UriContextError
from titanspan.support.uri import bind_uri_services

pytestmark = pytest.mark.unit


def test_uri_services_require_the_canonical_application_context() -> None:
    """Reject URI service binding when no application scope is active.

    A URI-specific ContextVar must not create an independent service context.
    """
    with (
        pytest.raises(UriContextError, match="active application context"),
        bind_uri_services(None, None),
    ):
        pytest.fail("URI services require an active application.")
