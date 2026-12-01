"""Define the explicit stage method pipeline value.

The immutable wrapper retains author-supplied stage behavior.
"""

from __future__ import annotations

from dataclasses import dataclass

from titanspan.pipeline.exceptions import EMPTY_STAGE_METHOD_ERROR


@dataclass(frozen=True, slots=True)
class StageMethod[InputT, OutputT]:
    """Select one explicit method on a stage object or resolved class.

    Attributes:
        stage: Instance or class resolved by the optional container.
        method: Public method invoked with the current pipeline value.
    """

    stage: object
    method: str

    def __post_init__(self) -> None:
        """Reject method selectors that cannot name a callable attribute.

        Raises:
            ValueError: If the method name is empty.
        """
        if not self.method:
            raise ValueError(EMPTY_STAGE_METHOD_ERROR)


__all__ = ["StageMethod"]
