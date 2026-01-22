"""
Production-Ready Reranking Module.

Provides cross-encoder based reranking to improve retrieval accuracy
by 20-30% over vector-only search.

Reranking Process:
1. Initial retrieval returns top-k candidates (e.g., 20-50)
2. Reranker scores each candidate against the query
3. Results are re-sorted by reranker score
4. Top-n results are returned (e.g., 5)

Benefits:
- More accurate relevance scoring than bi-encoder embeddings
- Captures fine-grained query-document relationships
- Works with any initial retrieval method
"""

import logging
from typing import List, Optional, Tuple
from dataclasses import dataclass
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)


# Check if sentence-transformers is available
SENTENCE_TRANSFORMERS_AVAILABLE = False
try:
    from sentence_transformers import CrossEncoder
    SENTENCE_TRANSFORMERS_AVAILABLE = True
    logger.info("✅ sentence-transformers available for reranking")
except ImportError:
    logger.info("ℹ️ sentence-transformers not installed - reranking will be skipped")


@dataclass
class RerankerConfig:
    """Configuration for reranking."""
    # Model settings
    model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    # Alternative models:
    # - "cross-encoder/ms-marco-MiniLM-L-12-v2" (larger, more accurate)
    # - "BAAI/bge-reranker-base" (good alternative)
    # - "BAAI/bge-reranker-large" (best accuracy)
    
    # Retrieval settings
    initial_retrieval_k: int = 20  # Get more candidates initially
    final_top_k: int = 5  # Return top-k after reranking
    
    # Score normalization
    normalize_scores: bool = True
    min_score_threshold: float = 0.0  # Filter out low-scoring results
    
    # Performance
    batch_size: int = 32
    max_length: int = 512  # Max tokens for cross-encoder


@dataclass
class RankedResult:
    """A reranked search result."""
    id: str
    content: str
    original_score: float  # Score from initial retrieval
    rerank_score: float  # Score from reranker
    final_score: float  # Combined or rerank score
    metadata: dict


class Reranker(ABC):
    """Abstract base class for rerankers."""
    
    @abstractmethod
    def rerank(
        self,
        query: str,
        results: List[dict],
        top_k: Optional[int] = None,
    ) -> List[RankedResult]:
        """
        Rerank search results based on query relevance.
        
        Args:
            query: The search query
            results: List of search results with 'content' and 'score' fields
            top_k: Number of top results to return
            
        Returns:
            List of RankedResult objects sorted by relevance
        """
        pass


class CrossEncoderReranker(Reranker):
    """
    Cross-encoder based reranker for accurate relevance scoring.
    
    Uses a cross-encoder model that jointly encodes query and document
    to produce a relevance score. More accurate than bi-encoder
    similarity but slower (hence used for reranking, not initial retrieval).
    """
    
    def __init__(self, config: Optional[RerankerConfig] = None):
        self.config = config or RerankerConfig()
        self._model = None
        self._initialized = False
    
    def _init_model(self):
        """Lazily initialize the cross-encoder model."""
        if self._initialized:
            return
        
        self._initialized = True
        
        if not SENTENCE_TRANSFORMERS_AVAILABLE:
            logger.warning("sentence-transformers not available for reranking")
            return
        
        try:
            self._model = CrossEncoder(
                self.config.model_name,
                max_length=self.config.max_length,
            )
            logger.info(f"✅ Loaded reranker model: {self.config.model_name}")
        except Exception as e:
            logger.error(f"Failed to load reranker model: {e}")
            self._model = None
    
    @property
    def is_available(self) -> bool:
        """Check if reranker is available."""
        self._init_model()
        return self._model is not None
    
    def rerank(
        self,
        query: str,
        results: List[dict],
        top_k: Optional[int] = None,
    ) -> List[RankedResult]:
        """
        Rerank search results using cross-encoder.
        
        Args:
            query: The search query
            results: List of search results with 'content' and 'score' fields
            top_k: Number of top results to return (default: config.final_top_k)
            
        Returns:
            List of RankedResult objects sorted by rerank score
        """
        if not results:
            return []
        
        top_k = top_k or self.config.final_top_k
        
        # If reranker not available, return original results
        self._init_model()
        if self._model is None:
            logger.debug("Reranker not available, returning original results")
            return self._convert_to_ranked_results(results, top_k)
        
        try:
            # Prepare query-document pairs for cross-encoder
            pairs = [(query, r.get("content", "")) for r in results]
            
            # Get reranker scores
            scores = self._model.predict(
                pairs,
                batch_size=self.config.batch_size,
                show_progress_bar=False,
            )
            
            # Normalize scores if configured
            if self.config.normalize_scores:
                scores = self._normalize_scores(scores)
            
            # Create ranked results
            ranked_results = []
            for i, (result, rerank_score) in enumerate(zip(results, scores)):
                original_score = result.get("score", 0.0)
                
                # Skip if below threshold
                if rerank_score < self.config.min_score_threshold:
                    continue
                
                ranked_results.append(RankedResult(
                    id=result.get("id", f"result_{i}"),
                    content=result.get("content", ""),
                    original_score=original_score,
                    rerank_score=float(rerank_score),
                    final_score=float(rerank_score),  # Use rerank score as final
                    metadata=result.get("metadata", {}),
                ))
            
            # Sort by rerank score (descending)
            ranked_results.sort(key=lambda x: x.rerank_score, reverse=True)
            
            # Return top-k
            ranked_results = ranked_results[:top_k]
            
            logger.debug(
                f"Reranked {len(results)} results -> {len(ranked_results)} "
                f"(top score: {ranked_results[0].rerank_score:.4f})"
                if ranked_results else ""
            )
            
            return ranked_results
            
        except Exception as e:
            logger.error(f"Reranking failed: {e}")
            return self._convert_to_ranked_results(results, top_k)
    
    def _normalize_scores(self, scores: List[float]) -> List[float]:
        """Normalize scores to [0, 1] range using sigmoid."""
        import numpy as np
        scores = np.array(scores)
        # Apply sigmoid to normalize
        normalized = 1 / (1 + np.exp(-scores))
        return normalized.tolist()
    
    def _convert_to_ranked_results(
        self,
        results: List[dict],
        top_k: int,
    ) -> List[RankedResult]:
        """Convert search results to RankedResult format (no reranking)."""
        ranked_results = []
        for i, result in enumerate(results[:top_k]):
            score = result.get("score", 0.0)
            ranked_results.append(RankedResult(
                id=result.get("id", f"result_{i}"),
                content=result.get("content", ""),
                original_score=score,
                rerank_score=score,  # Use original score
                final_score=score,
                metadata=result.get("metadata", {}),
            ))
        return ranked_results
    
    def rerank_with_scores(
        self,
        query: str,
        documents: List[str],
    ) -> List[Tuple[int, float]]:
        """
        Get rerank scores for documents without full result conversion.
        
        Args:
            query: The search query
            documents: List of document texts
            
        Returns:
            List of (index, score) tuples sorted by score descending
        """
        self._init_model()
        if self._model is None or not documents:
            return [(i, 0.0) for i in range(len(documents))]
        
        try:
            pairs = [(query, doc) for doc in documents]
            scores = self._model.predict(
                pairs,
                batch_size=self.config.batch_size,
                show_progress_bar=False,
            )
            
            # Create (index, score) pairs and sort
            indexed_scores = list(enumerate(scores))
            indexed_scores.sort(key=lambda x: x[1], reverse=True)
            
            return [(idx, float(score)) for idx, score in indexed_scores]
            
        except Exception as e:
            logger.error(f"Reranking failed: {e}")
            return [(i, 0.0) for i in range(len(documents))]


class NoOpReranker(Reranker):
    """
    No-op reranker that returns results unchanged.
    
    Used when reranking is disabled or unavailable.
    """
    
    def rerank(
        self,
        query: str,
        results: List[dict],
        top_k: Optional[int] = None,
    ) -> List[RankedResult]:
        """Return results without reranking."""
        top_k = top_k or 5
        
        ranked_results = []
        for i, result in enumerate(results[:top_k]):
            score = result.get("score", 0.0)
            ranked_results.append(RankedResult(
                id=result.get("id", f"result_{i}"),
                content=result.get("content", ""),
                original_score=score,
                rerank_score=score,
                final_score=score,
                metadata=result.get("metadata", {}),
            ))
        
        return ranked_results


def get_reranker(config: Optional[RerankerConfig] = None) -> Reranker:
    """
    Get a reranker instance.
    
    Returns CrossEncoderReranker if available, NoOpReranker otherwise.
    """
    if SENTENCE_TRANSFORMERS_AVAILABLE:
        return CrossEncoderReranker(config)
    else:
        logger.info("Reranking not available, using no-op reranker")
        return NoOpReranker()

