"""Configure deterministic provider transports for integration tests.

No fixture credentials refer to a real model-provider account.
"""

from collections.abc import Mapping
from uuid import uuid4

import httpx2


def configuration(provider: str) -> Mapping[str, object]:
    """Configure a provider against a transport-only endpoint.

    Args:
        provider: Supported provider name.

    Returns:
        Application AI settings with no real service credential.
    """
    return {
        "default": provider,
        "providers": {
            provider: {
                "model": "test-model",
                "api_key": "testing",  # pragma: allowlist secret
                "base_url": "https://ai.test",
                "retries": 0,
            }
        },
    }


def openai_response(
    message: Mapping[str, object],
) -> httpx2.Response:
    """Build a minimal native chat-completion response for transport tests.

    Args:
        message: Assistant message or tool-call request.

    Returns:
        A unique provider response suitable for persisted conversations.
    """
    return httpx2.Response(
        200,
        json={
            "id": f"test-{uuid4().hex}",
            "object": "chat.completion",
            "created": 0,
            "model": "test-model",
            "choices": [
                {
                    "index": 0,
                    "message": dict(message),
                    "finish_reason": "tool_calls"
                    if message.get("tool_calls")
                    else "stop",
                }
            ],
        },
    )
