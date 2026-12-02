"""Share fluent header updates across native response adapters.

The response owns the mutable native header collection.
"""

from collections.abc import Mapping
from typing import Self

from starlette.responses import Response as BaseResponse


class ResponseHeaders(BaseResponse):
    """Provide fluent updates on native response headers.

    Concrete response adapters retain transport and rendering ownership.
    """

    def header(self, name: str, value: str) -> Self:
        """Set a response header.

        Args:
            name: Header name.
            value: Header value.

        Returns:
            This response.
        """
        self.headers[name] = value
        return self

    def with_headers(self, headers: Mapping[str, str]) -> Self:
        """Set several response headers.

        Args:
            headers: Headers to merge into the response.

        Returns:
            This response.
        """
        self.headers.update(headers)
        return self


__all__ = ["ResponseHeaders"]
