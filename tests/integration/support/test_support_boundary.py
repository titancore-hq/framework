"""Verify support utilities compose without external infrastructure.

This declaration defines a documented Titanspan boundary.
"""

import pytest

from titanspan.support import Arr, Str

pytestmark = pytest.mark.integration


def test_support_utilities_compose_nested_data_and_text() -> None:
    """Use array extraction and fluent text transformation together.

    This declaration defines a documented Titanspan boundary.
    """
    records = {"user": {"display_name": "Titanspan Framework"}}
    display_name = Arr.string(records, "user.display_name")

    assert Str.of(display_name).snake().to_string() == "titanspan_framework"
