"""Verify the runnable example's plain injection and controller routes.

The example remains a real application consumer of the framework API.
"""

from importlib import import_module
from typing import TYPE_CHECKING, cast

import pytest
from fastapi.testclient import TestClient

if TYPE_CHECKING:
    from fastapi import FastAPI

pytestmark = [pytest.mark.integration, pytest.mark.architecture]
HTTP_OK = 200


def test_example_serves_function_and_controller_actions() -> None:
    """Serve both documented styles through the example application's host.

    The kernel discovers the controller declaration from routes/api.py.
    """
    example = import_module("app")
    host = cast("FastAPI", example.app)
    with TestClient(host) as client:
        for path in ("/", "/welcome"):
            response = client.get(path)
            assert response.status_code == HTTP_OK
            assert response.json() == {"message": "Hello, Titancore"}
