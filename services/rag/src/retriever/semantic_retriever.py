"""
Enhanced Semantic Retriever for RAG pipeline.

Provides:
- Vector similarity search
- Hybrid search (vector + BM25 keyword)
- Cross-encoder reranking for improved accuracy
"""

from typing import List, Optional, Dict, Any
from pydantic import BaseModel
import logging

from ..vector_store import VectorStore, SearchResult

logger = logging.getLogger(__name__)


class RetrievalResult(BaseModel):
    """Result from semantic retrieval."""
    chunks: List[SearchResult]
    query: str
    total_results: int
    filters_applied: Optional[Dict[str, Any]] = None
    retrieval_method: str = "vector"  # "vector", "hybrid", "reranked"


class SemanticRetriever:
    """
    Enhanced retriever with reranking and hybrid search capabilities.
    
    Features:
    - Vector similarity search (default)
    - Hybrid search combining vector + BM25 keyword matching
    - Cross-encoder reranking for improved accuracy
    """

    def __init__(
        self,
        vector_store: VectorStore,
        default_top_k: int = 5,
        min_score_threshold: float = 0.3,
        enable_reranking: bool = True,
        enable_hybrid: bool = True,
    ):
        self.vector_store = vector_store
        self.default_top_k = default_top_k
        self.min_score_threshold = min_score_threshold
        self._enable_reranking = enable_reranking
        self._enable_hybrid = enable_hybrid
        
        # Lazily initialized components
        self._reranker = None
        self._hybrid_searcher = None
        self._reranker_initialized = False
        self._hybrid_initialized = False
    
    def _init_reranker(self):
        """Initialize reranker on first use."""
        if self._reranker_initialized:
            return
        
        self._reranker_initialized = True
        
        if not self._enable_reranking:
            return
        
        try:
            from ..retrieval import CrossEncoderReranker, RerankerConfig
            config = RerankerConfig(
                model_name="cross-encoder/ms-marco-MiniLM-L-6-v2",
                initial_retrieval_k=20,
                final_top_k=self.default_top_k,
            )
            self._reranker = CrossEncoderReranker(config)
            logger.info("✅ Cross-encoder reranker initialized")
        except ImportError as e:
            logger.info(f"ℹ️ Reranker not available: {e}")
        except Exception as e:
            logger.warning(f"⚠️ Failed to initialize reranker: {e}")
    
    def _init_hybrid_searcher(self):
        """Initialize hybrid searcher on first use."""
        if self._hybrid_initialized:
            return
        
        self._hybrid_initialized = True
        
        if not self._enable_hybrid:
            return
        
        try:
            from ..retrieval import HybridSearcher, HybridSearchConfig
            config = HybridSearchConfig(
                vector_weight=0.7,
                keyword_weight=0.3,
                fusion_method="rrf",
            )
            self._hybrid_searcher = HybridSearcher(config)
            logger.info("✅ Hybrid searcher initialized")
        except ImportError as e:
            logger.info(f"ℹ️ Hybrid search not available: {e}")
        except Exception as e:
            logger.warning(f"⚠️ Failed to initialize hybrid searcher: {e}")

    async def retrieve(
        self,
        query: str,
        top_k: Optional[int] = None,
        filters: Optional[Dict[str, Any]] = None,
        min_score: Optional[float] = None,
        use_reranking: bool = True,
    ) -> RetrievalResult:
        """
        Retrieve relevant chunks for a query with optional reranking.

        Args:
            query: The search query
            top_k: Number of results to return
            filters: Metadata filters
            min_score: Minimum similarity score threshold
            use_reranking: Whether to apply cross-encoder reranking

        Returns:
            RetrievalResult with matching chunks
        """
        k = top_k or self.default_top_k
        threshold = min_score or self.min_score_threshold
        retrieval_method = "vector"

        logger.info(f"🔍 SemanticRetriever.retrieve: query='{query}', top_k={k}, threshold={threshold}, filters={filters}")

        # Get more results for reranking
        initial_k = k * 4 if use_reranking and self._enable_reranking else k * 2

        # Search vector store
        results = await self.vector_store.search(
            query=query,
            top_k=initial_k,
            filters=filters,
        )

        logger.info(f"📊 Vector store search returned {len(results)} results")

        # Apply reranking if enabled
        if use_reranking and self._enable_reranking and results:
            self._init_reranker()
            if self._reranker and self._reranker.is_available:
                try:
                    # Convert to dict format for reranker
                    result_dicts = [
                        {
                            "id": r.id,
                            "content": r.content,
                            "score": r.score,
                            "metadata": r.metadata,
                        }
                        for r in results
                    ]
                    
                    # Rerank
                    reranked = self._reranker.rerank(query, result_dicts, top_k=k * 2)
                    
                    # Convert back to SearchResult format
                    results = [
                        SearchResult(
                            id=r.id,
                            content=r.content,
                            score=r.final_score,  # Use rerank score
                            metadata={**r.metadata, "original_score": r.original_score},
                        )
                        for r in reranked
                    ]
                    retrieval_method = "reranked"
                    logger.info(f"🔄 Reranked to {len(results)} results")
                except Exception as e:
                    logger.warning(f"Reranking failed: {e}, using original results")

        # Filter by score threshold
        filtered_results = [r for r in results if r.score >= threshold][:k]

        logger.info(f"✅ After filtering (threshold={threshold}): {len(filtered_results)} chunks")
        
        if filtered_results:
            logger.info("📋 Retrieved chunks:")
            for i, result in enumerate(filtered_results, 1):
                logger.info(f"   [{i}] ID: {result.id}, Score: {result.score:.4f}, Metadata: {result.metadata}")
        else:
            logger.warning(f"⚠️  No chunks passed the score threshold ({threshold})")
            if results:
                logger.info(f"   Top result score: {results[0].score:.4f} (below threshold)")

        return RetrievalResult(
            chunks=filtered_results,
            query=query,
            total_results=len(filtered_results),
            filters_applied=filters,
            retrieval_method=retrieval_method,
        )
    
    async def retrieve_hybrid(
        self,
        query: str,
        top_k: Optional[int] = None,
        filters: Optional[Dict[str, Any]] = None,
        min_score: Optional[float] = None,
        use_reranking: bool = True,
    ) -> RetrievalResult:
        """
        Hybrid retrieval combining vector search and BM25 keyword search.
        
        This method provides better recall by combining:
        1. Dense retrieval (vector similarity)
        2. Sparse retrieval (BM25 keyword matching)
        
        Args:
            query: The search query
            top_k: Number of results to return
            filters: Metadata filters
            min_score: Minimum score threshold
            use_reranking: Whether to apply reranking after hybrid fusion
            
        Returns:
            RetrievalResult with hybrid search results
        """
        k = top_k or self.default_top_k
        threshold = min_score or self.min_score_threshold
        retrieval_method = "hybrid"
        
        # Initialize hybrid searcher
        self._init_hybrid_searcher()
        
        # Get vector search results
        vector_results = await self.vector_store.search(
            query=query,
            top_k=k * 3,  # Get more for fusion
            filters=filters,
        )
        
        logger.info(f"📊 Vector search: {len(vector_results)} results")
        
        # If hybrid searcher not available, fall back to vector-only
        if not self._hybrid_searcher:
            return await self.retrieve(query, top_k, filters, min_score, use_reranking)
        
        # Index documents for BM25 (if not already indexed)
        doc_dicts = [
            {"id": r.id, "content": r.content, "metadata": r.metadata}
            for r in vector_results
        ]
        self._hybrid_searcher.index_documents(doc_dicts)
        
        # Perform hybrid search
        vector_dicts = [
            {"id": r.id, "content": r.content, "score": r.score, "metadata": r.metadata}
            for r in vector_results
        ]
        hybrid_results = self._hybrid_searcher.hybrid_search(query, vector_dicts, top_k=k * 2)
        
        logger.info(f"🔀 Hybrid fusion: {len(hybrid_results)} results")
        
        # Convert to SearchResult format
        results = [
            SearchResult(
                id=r.id,
                content=r.content,
                score=r.final_score,
                metadata={
                    **r.metadata,
                    "vector_score": r.vector_score,
                    "keyword_score": r.keyword_score,
                    "vector_rank": r.vector_rank,
                    "keyword_rank": r.keyword_rank,
                },
            )
            for r in hybrid_results
        ]
        
        # Apply reranking if enabled
        if use_reranking and self._enable_reranking and results:
            self._init_reranker()
            if self._reranker and self._reranker.is_available:
                try:
                    result_dicts = [
                        {"id": r.id, "content": r.content, "score": r.score, "metadata": r.metadata}
                        for r in results
                    ]
                    reranked = self._reranker.rerank(query, result_dicts, top_k=k)
                    
                    results = [
                        SearchResult(
                            id=r.id,
                            content=r.content,
                            score=r.final_score,
                            metadata={**r.metadata, "hybrid_score": r.original_score},
                        )
                        for r in reranked
                    ]
                    retrieval_method = "hybrid+reranked"
                    logger.info(f"🔄 Reranked hybrid results: {len(results)}")
                except Exception as e:
                    logger.warning(f"Reranking failed: {e}")
        
        # Filter by threshold
        filtered_results = [r for r in results if r.score >= threshold][:k]
        
        logger.info(f"✅ Final hybrid results: {len(filtered_results)} chunks")
        
        return RetrievalResult(
            chunks=filtered_results,
            query=query,
            total_results=len(filtered_results),
            filters_applied=filters,
            retrieval_method=retrieval_method,
        )

    async def retrieve_by_transcript(
        self,
        query: str,
        transcript_ids: List[str],
        top_k: Optional[int] = None,
    ) -> RetrievalResult:
        """Retrieve from specific transcripts."""
        return await self.retrieve(
            query=query,
            top_k=top_k,
            filters={"transcript_id": transcript_ids},
        )

    async def retrieve_by_language(
        self,
        query: str,
        language: str,
        top_k: Optional[int] = None,
    ) -> RetrievalResult:
        """Retrieve from transcripts in a specific language."""
        return await self.retrieve(
            query=query,
            top_k=top_k,
            filters={"language": language},
        )

    async def hybrid_retrieve(
        self,
        query: str,
        top_k: Optional[int] = None,
        include_summaries: bool = True,
        include_transcripts: bool = True,
    ) -> RetrievalResult:
        """
        Hybrid retrieval combining different document types.
        """
        all_results = []
        k = top_k or self.default_top_k

        # Retrieve from transcripts
        if include_transcripts:
            transcript_results = await self.vector_store.search(
                query=query,
                top_k=k,
                filters={"type": None},  # Transcripts don't have type field
            )
            all_results.extend(transcript_results)

        # Retrieve from summaries
        if include_summaries:
            summary_results = await self.vector_store.search(
                query=query,
                top_k=k,
                filters={"type": "summary"},
            )
            all_results.extend(summary_results)

            # Also get key points
            keypoint_results = await self.vector_store.search(
                query=query,
                top_k=k,
                filters={"type": "key_point"},
            )
            all_results.extend(keypoint_results)

        # Deduplicate and sort by score
        seen_ids = set()
        unique_results = []
        for result in sorted(all_results, key=lambda x: x.score, reverse=True):
            if result.id not in seen_ids:
                seen_ids.add(result.id)
                unique_results.append(result)

        return RetrievalResult(
            chunks=unique_results[:k],
            query=query,
            total_results=len(unique_results[:k]),
        )
