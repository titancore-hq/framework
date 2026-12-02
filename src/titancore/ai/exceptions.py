"""Define expected AI configuration and execution failures.

Provider failure messages are suppressed before ordinary exception logging.
"""

DUPLICATE_TOOL_MESSAGE = "AI tool names must be unique."
INVALID_TOOL_MESSAGE = "AI tools require a callable or handle method."
DATABASE_MESSAGE = "AI checkpoints require Redis database 0."
CLOSED_MESSAGE = "The AI service is closed."
CACHE_REQUIRED_MESSAGE = (
    "Durable execution requires the Redis cache repository."
)
EMPTY_WORKFLOW_MESSAGE = "A workflow requires at least one step."
FROZEN_WORKFLOW_MESSAGE = "Workflow steps must be defined before execution."
MISSING_THREAD_MESSAGE = "The workflow thread has not started."
INVALID_THREAD_MESSAGE = "A nonempty workflow thread identifier is required."


class AIError(RuntimeError):
    """Report an AI service failure through the framework boundary.

    Native details remain in suppressed context for explicit debugging.
    """


__all__ = ["AIError"]
