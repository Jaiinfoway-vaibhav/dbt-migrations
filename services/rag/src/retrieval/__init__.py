"""
Production-Ready Retrieval Enhancement Module.

Provides:
- Reranking with CrossEncoder models
- Hybrid search (vector + BM25 keyword search)
- Query expansion and transformation
"""

from .reranker import (
    Reranker,
    CrossEncoderReranker,
    RerankerConfig,
)
from .hybrid_search import (
    HybridSearcher,
    BM25Index,
    HybridSearchConfig,
    HybridSearchResult,
)

__all__ = [
    # Reranking
    "Reranker",
    "CrossEncoderReranker",
    "RerankerConfig",
    # Hybrid Search
    "HybridSearcher",
    "BM25Index",
    "HybridSearchConfig",
    "HybridSearchResult",
]

