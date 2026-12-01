"""Create immutable pipeline builders using the active container.

The facade owns no stage or execution state.
"""

from titanspan.facades.app import App
from titanspan.pipeline.pipeline import Pipeline as PipelineBuilder


class Pipeline:
    """Start a typed processing chain with application stage resolution.

    Each call returns an independent immutable builder.
    """

    @classmethod
    def send[T](cls, value: T) -> PipelineBuilder[T, T]:
        """Send a value through a new application-owned processing chain.

        Args:
            value: Initial pipeline value.

        Returns:
            Builder resolving class stages through the current application.
        """
        return PipelineBuilder[T, T](container=App.application()).send(value)


__all__ = ["Pipeline"]
