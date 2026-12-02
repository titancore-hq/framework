"""Validate bounded JSON at the framework queue boundary.

No Python classes, credentials or pickled objects are transported.
"""

import json

MAX_PAYLOAD_BYTES = 65_536


def validate_json(value: object) -> None:
    """Reject non-JSON and oversized application payloads or results.

    Args:
        value: JSON-compatible data.
    """
    encoded = json.dumps(value, allow_nan=False).encode()
    if len(encoded) > MAX_PAYLOAD_BYTES:
        message = "Queue data exceeds the 64 KiB limit."
        raise ValueError(message)


__all__ = ["validate_json"]
