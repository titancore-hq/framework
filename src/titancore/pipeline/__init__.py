"""Expose ordered synchronous and asynchronous processing pipelines.

The package coordinates stages without owning a scheduler or task runtime.
"""

from titancore.pipeline.continuation_stage import ContinuationStage
from titancore.pipeline.exceptions import PipelineExecutionError
from titancore.pipeline.helpers import pipeline
from titancore.pipeline.pipeline import Pipeline
from titancore.pipeline.stage_method import StageMethod

__all__ = [
    "ContinuationStage",
    "Pipeline",
    "PipelineExecutionError",
    "StageMethod",
    "pipeline",
]
