"""Verify reusable fusion preserves complete application source identities.

Independent retrieval score scales never enter rank accumulation.
"""

import pytest

from titancore.ai.tools.rag import reciprocal_rank_fusion

pytestmark = pytest.mark.unit


def test_rank_fusion_deduplicates_each_source_rank_list() -> None:
    """Fuse shared identities and avoid duplicate amplification in one group.

    Repeated identities contribute only once per independent retrieval.
    """
    groups = [
        [("document-a", "chunk"), ("document-a", "chunk")],
        [("document-b", "chunk"), ("document-a", "chunk")],
    ]
    results = reciprocal_rank_fusion(groups, key=lambda item: item)
    assert results[0][0] == ("document-a", "chunk")
    assert len(results) == len(groups)
    assert reciprocal_rank_fusion([], key=str) == []
    assert reciprocal_rank_fusion(groups, key=lambda item: item, limit=0) == []
    with pytest.raises(ValueError, match="positive constant"):
        reciprocal_rank_fusion(groups, key=lambda item: item, rank_constant=0)
    with pytest.raises(ValueError, match="nonnegative"):
        reciprocal_rank_fusion(groups, key=lambda item: item, limit=-1)
