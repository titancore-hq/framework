"""Define errors raised by invalid Pipeline configuration or execution.

Pipeline errors distinguish framework execution constraints from stage
exceptions, which propagate unchanged.
"""

VALUE_REQUIRED_ERROR = "Send a value before executing a pipeline."
MIDDLEWARE_MODE_ERROR = (
    "Pipeline middleware requires a handler for the selected execution mode."
)
SYNC_AWAITABLE_ERROR = (
    "A synchronous pipeline stage returned an awaitable. "
    "Use then_return_async or then_async."
)
INVALID_STAGE_ERROR = (
    "Pipeline stages must be callable, expose handle, or use stage_method."
)
EMPTY_STAGE_METHOD_ERROR = "A pipeline stage method name cannot be empty."
EMPTY_MIDDLEWARE_ERROR = "Pipeline middleware requires a sync or async handler."


class PipelineExecutionError(RuntimeError):
    """Report invalid pipeline configuration or a sync/async mismatch.

    Application exceptions raised by stages remain unwrapped.
    """


__all__ = ["PipelineExecutionError"]
