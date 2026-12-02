"""Verify lexical retrieval delegates scoring to the configured dependency.

Application data projection remains outside the ranking service.
"""

import pytest

from titancore.ai.tools.rag import BM25

pytestmark = pytest.mark.unit


def test_bm25_ranks_generic_authorized_inputs() -> None:
    """Rank source objects without assuming their schema or permissions.

    Empty queries and absent terms do not invent lexical results.
    """
    items = ["gateway retry recovery", "security policy", "gateway routing"]
    ranker = BM25(items, text=str)
    results = ranker.search("retry recovery")
    assert results[0][0] == items[0]
    assert results[0][1] > 0
    assert ranker.search("") == []
    assert ranker.search("absent") == []
    assert ranker.search("gateway", limit=0) == []
    assert BM25[str]([], text=str).search("gateway") == []
    assert BM25([""], text=str).search("gateway") == []


@pytest.mark.parametrize(("k1", "b"), [(0, 0.75), (1.5, -1), (1.5, 2)])
def test_bm25_rejects_invalid_parameters(k1: float, b: float) -> None:
    """Reject unsupported ranking parameters before constructing the backend.

    Args:
        k1: Saturation parameter.
        b: Length normalization parameter.
    """
    with pytest.raises(ValueError, match="parameters"):
        BM25(["document"], text=str, k1=k1, b=b)
