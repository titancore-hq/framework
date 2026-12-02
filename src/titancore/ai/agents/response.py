"""Expose provider-independent application responses.

Native model messages remain inside the agent adapter.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Response[OutputT]:
    """Carry assistant text, typed output, and normalized token counts.

    Attributes:
        text: Assistant text returned by the model.
        output: Text or an application Pydantic output model.
        usage: Native input, output, and total token counts when provided.
    """

    text: str
    output: OutputT
    usage: dict[str, int]


__all__ = ["Response"]
