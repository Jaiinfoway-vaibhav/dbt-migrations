"""
Hybrid Search Module - Combining Vector and Keyword Search.

Provides hybrid retrieval that combines:
1. Dense retrieval (vector similarity search)
2. Sparse retrieval (BM25 keyword matching)

Benefits:
- Better recall than vector-only search
- Captures exact term matches that embeddings might miss
- More robust across different query types
- Especially effective for:
  - Exact name/term matching
  - Technical terminology
  - Rare words not well represented in embeddings
"""

import logging
import math
from typing import List, Optional, Dict, Any, Set
from dataclasses import dataclass, field
from collections import defaultdict

logger = logging.getLogger(__name__)


# Check if rank_bm25 is available
BM25_AVAILABLE = False
try:
    from rank_bm25 import BM25Okapi
    BM25_AVAILABLE = True
    logger.info("✅ rank_bm25 available for hybrid search")
except ImportError:
    logger.info("ℹ️ rank_bm25 not installed - keyword search will be limited")


@dataclass
class HybridSearchConfig:
    """Configuration for hybrid search."""
    # Fusion settings
    vector_weight: float = 0.7  # Weight for vector search scores
    keyword_weight: float = 0.3  # Weight for BM25 scores
    fusion_method: str = "rrf"  # "rrf" (Reciprocal Rank Fusion) or "weighted"
    
    # RRF settings
    rrf_k: int = 60  # RRF constant (typically 60)
    
    # BM25 settings
    bm25_k1: float = 1.5  # Term frequency saturation
    bm25_b: float = 0.75  # Length normalization
    
    # Retrieval settings
    initial_k: int = 20  # Initial retrieval size for each method
    final_k: int = 10  # Final number of results after fusion
    
    # Preprocessing
    lowercase: bool = True
    remove_stopwords: bool = True
    min_token_length: int = 2


@dataclass
class HybridSearchResult:
    """A result from hybrid search."""
    id: str
    content: str
    vector_score: float = 0.0
    keyword_score: float = 0.0
    final_score: float = 0.0
    vector_rank: int = 0
    keyword_rank: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)


class BM25Index:
    """
    BM25 keyword search index.
    
    Provides fast keyword-based retrieval using the BM25 algorithm,
    which is the standard for lexical search in information retrieval.
    """
    
    # Common English stopwords
    STOPWORDS: Set[str] = {
        "a", "an", "and", "are", "as", "at", "be", "by", "for", "from",
        "has", "he", "in", "is", "it", "its", "of", "on", "that", "the",
        "to", "was", "were", "will", "with", "the", "this", "but", "they",
        "have", "had", "what", "when", "where", "who", "which", "why", "how",
        "all", "each", "every", "both", "few", "more", "most", "other", "some",
        "such", "no", "nor", "not", "only", "own", "same", "so", "than", "too",
        "very", "can", "just", "should", "now", "i", "you", "we", "our", "your",
    }
    
    def __init__(self, config: Optional[HybridSearchConfig] = None):
        self.config = config or HybridSearchConfig()
        self._documents: List[Dict[str, Any]] = []
        self._tokenized_docs: List[List[str]] = []
        self._bm25 = None
        self._doc_id_to_idx: Dict[str, int] = {}
    
    def _tokenize(self, text: str) -> List[str]:
        """Tokenize text for BM25 indexing."""
        if self.config.lowercase:
            text = text.lower()
        
        # Simple word tokenization
        import re
        tokens = re.findall(r'\b\w+\b', text)
        
        # Filter tokens
        filtered = []
        for token in tokens:
            # Skip short tokens
            if len(token) < self.config.min_token_length:
                continue
            
            # Skip stopwords
            if self.config.remove_stopwords and token in self.STOPWORDS:
                continue
            
            filtered.append(token)
        
        return filtered
    
    def add_documents(self, documents: List[Dict[str, Any]]):
        """
        Add documents to the BM25 index.
        
        Args:
            documents: List of documents with 'id' and 'content' fields
        """
        for doc in documents:
            doc_id = doc.get("id", f"doc_{len(self._documents)}")
            content = doc.get("content", "")
            
            # Skip duplicates
            if doc_id in self._doc_id_to_idx:
                continue
            
            # Tokenize
            tokens = self._tokenize(content)
            
            # Store
            self._doc_id_to_idx[doc_id] = len(self._documents)
            self._documents.append(doc)
            self._tokenized_docs.append(tokens)
        
        # Rebuild BM25 index
        self._rebuild_index()
    
    def _rebuild_index(self):
        """Rebuild the BM25 index after adding documents."""
        if not self._tokenized_docs:
            self._bm25 = None
            return
        
        if BM25_AVAILABLE:
            self._bm25 = BM25Okapi(
                self._tokenized_docs,
                k1=self.config.bm25_k1,
                b=self.config.bm25_b,
            )
        else:
            self._bm25 = SimpleBM25(
                self._tokenized_docs,
                k1=self.config.bm25_k1,
                b=self.config.bm25_b,
            )
        
        logger.debug(f"BM25 index built with {len(self._documents)} documents")
    
    def search(
        self,
        query: str,
        top_k: int = 10,
    ) -> List[Dict[str, Any]]:
        """
        Search for documents matching the query.
        
        Args:
            query: Search query
            top_k: Number of results to return
            
        Returns:
            List of documents with BM25 scores
        """
        if not self._bm25 or not self._documents:
            return []
        
        # Tokenize query
        query_tokens = self._tokenize(query)
        
        if not query_tokens:
            return []
        
        # Get BM25 scores
        scores = self._bm25.get_scores(query_tokens)
        
        # Get top-k indices
        import numpy as np
        top_indices = np.argsort(scores)[::-1][:top_k]
        
        # Build results
        results = []
        for rank, idx in enumerate(top_indices):
            if scores[idx] > 0:
                doc = self._documents[idx].copy()
                doc["bm25_score"] = float(scores[idx])
                doc["bm25_rank"] = rank + 1
                results.append(doc)
        
        return results
    
    def clear(self):
        """Clear the index."""
        self._documents = []
        self._tokenized_docs = []
        self._bm25 = None
        self._doc_id_to_idx = {}


class SimpleBM25:
    """
    Simple BM25 implementation when rank_bm25 is not available.
    """
    
    def __init__(
        self,
        corpus: List[List[str]],
        k1: float = 1.5,
        b: float = 0.75,
    ):
        self.k1 = k1
        self.b = b
        self.corpus = corpus
        self.doc_len = [len(doc) for doc in corpus]
        self.avgdl = sum(self.doc_len) / len(corpus) if corpus else 0
        self.n_docs = len(corpus)
        
        # Build document frequency dictionary
        self.df = defaultdict(int)
        for doc in corpus:
            for term in set(doc):
                self.df[term] += 1
        
        # Pre-compute IDF
        self.idf = {}
        for term, df in self.df.items():
            self.idf[term] = math.log((self.n_docs - df + 0.5) / (df + 0.5) + 1)
    
    def get_scores(self, query: List[str]) -> List[float]:
        """Calculate BM25 scores for all documents."""
        scores = []
        for i, doc in enumerate(self.corpus):
            score = self._score_doc(query, doc, self.doc_len[i])
            scores.append(score)
        return scores
    
    def _score_doc(
        self,
        query: List[str],
        doc: List[str],
        doc_len: int,
    ) -> float:
        """Calculate BM25 score for a single document."""
        score = 0.0
        
        # Count term frequencies in document
        tf = defaultdict(int)
        for term in doc:
            tf[term] += 1
        
        # Calculate score
        for term in query:
            if term not in tf:
                continue
            
            idf = self.idf.get(term, 0)
            term_freq = tf[term]
            
            # BM25 formula
            numerator = idf * term_freq * (self.k1 + 1)
            denominator = term_freq + self.k1 * (1 - self.b + self.b * doc_len / self.avgdl)
            score += numerator / denominator
        
        return score


class HybridSearcher:
    """
    Hybrid search combining vector and keyword retrieval.
    
    Uses Reciprocal Rank Fusion (RRF) or weighted combination
    to merge results from both retrieval methods.
    """
    
    def __init__(
        self,
        config: Optional[HybridSearchConfig] = None,
    ):
        self.config = config or HybridSearchConfig()
        self._bm25_index = BM25Index(self.config)
        self._indexed_doc_ids: Set[str] = set()
    
    def index_documents(self, documents: List[Dict[str, Any]]):
        """
        Add documents to the keyword index.
        
        Note: Vector index is managed separately (e.g., pgvector).
        This only indexes for BM25 keyword search.
        
        Args:
            documents: List of documents with 'id' and 'content' fields
        """
        new_docs = [
            doc for doc in documents 
            if doc.get("id") not in self._indexed_doc_ids
        ]
        
        if new_docs:
            self._bm25_index.add_documents(new_docs)
            for doc in new_docs:
                self._indexed_doc_ids.add(doc.get("id"))
            
            logger.debug(f"Indexed {len(new_docs)} documents for keyword search")
    
    def hybrid_search(
        self,
        query: str,
        vector_results: List[Dict[str, Any]],
        top_k: Optional[int] = None,
    ) -> List[HybridSearchResult]:
        """
        Perform hybrid search combining vector and keyword results.
        
        Args:
            query: Search query
            vector_results: Results from vector search (with 'id', 'content', 'score')
            top_k: Number of results to return
            
        Returns:
            List of HybridSearchResult objects
        """
        top_k = top_k or self.config.final_k
        
        # Get keyword search results
        keyword_results = self._bm25_index.search(query, self.config.initial_k)
        
        # If no keyword results, return vector results with hybrid format
        if not keyword_results:
            return self._convert_vector_only(vector_results, top_k)
        
        # Combine using configured fusion method
        if self.config.fusion_method == "rrf":
            return self._rrf_fusion(vector_results, keyword_results, top_k)
        else:
            return self._weighted_fusion(vector_results, keyword_results, top_k)
    
    def _rrf_fusion(
        self,
        vector_results: List[Dict[str, Any]],
        keyword_results: List[Dict[str, Any]],
        top_k: int,
    ) -> List[HybridSearchResult]:
        """
        Reciprocal Rank Fusion (RRF) to combine results.
        
        RRF Score = sum(1 / (k + rank)) for each result list
        """
        k = self.config.rrf_k
        
        # Calculate RRF scores
        rrf_scores: Dict[str, float] = defaultdict(float)
        doc_data: Dict[str, Dict[str, Any]] = {}
        vector_ranks: Dict[str, int] = {}
        keyword_ranks: Dict[str, int] = {}
        
        # Process vector results
        for rank, result in enumerate(vector_results, 1):
            doc_id = result.get("id", "")
            rrf_scores[doc_id] += 1 / (k + rank)
            vector_ranks[doc_id] = rank
            doc_data[doc_id] = {
                "content": result.get("content", ""),
                "metadata": result.get("metadata", {}),
                "vector_score": result.get("score", 0.0),
            }
        
        # Process keyword results
        for rank, result in enumerate(keyword_results, 1):
            doc_id = result.get("id", "")
            rrf_scores[doc_id] += 1 / (k + rank)
            keyword_ranks[doc_id] = rank
            if doc_id not in doc_data:
                doc_data[doc_id] = {
                    "content": result.get("content", ""),
                    "metadata": result.get("metadata", {}),
                    "vector_score": 0.0,
                }
            doc_data[doc_id]["keyword_score"] = result.get("bm25_score", 0.0)
        
        # Sort by RRF score
        sorted_ids = sorted(rrf_scores.keys(), key=lambda x: rrf_scores[x], reverse=True)
        
        # Build results
        results = []
        for doc_id in sorted_ids[:top_k]:
            data = doc_data[doc_id]
            results.append(HybridSearchResult(
                id=doc_id,
                content=data["content"],
                vector_score=data.get("vector_score", 0.0),
                keyword_score=data.get("keyword_score", 0.0),
                final_score=rrf_scores[doc_id],
                vector_rank=vector_ranks.get(doc_id, 0),
                keyword_rank=keyword_ranks.get(doc_id, 0),
                metadata=data["metadata"],
            ))
        
        logger.debug(
            f"RRF fusion: {len(vector_results)} vector + {len(keyword_results)} keyword "
            f"-> {len(results)} hybrid results"
        )
        
        return results
    
    def _weighted_fusion(
        self,
        vector_results: List[Dict[str, Any]],
        keyword_results: List[Dict[str, Any]],
        top_k: int,
    ) -> List[HybridSearchResult]:
        """
        Weighted combination of vector and keyword scores.
        
        Final Score = vector_weight * vector_score + keyword_weight * keyword_score
        """
        # Normalize scores to [0, 1] range
        vector_scores = self._normalize_scores([r.get("score", 0) for r in vector_results])
        keyword_scores = self._normalize_scores([r.get("bm25_score", 0) for r in keyword_results])
        
        # Build score maps
        combined_scores: Dict[str, float] = {}
        doc_data: Dict[str, Dict[str, Any]] = {}
        vector_ranks: Dict[str, int] = {}
        keyword_ranks: Dict[str, int] = {}
        
        # Process vector results
        for rank, (result, norm_score) in enumerate(zip(vector_results, vector_scores), 1):
            doc_id = result.get("id", "")
            combined_scores[doc_id] = self.config.vector_weight * norm_score
            vector_ranks[doc_id] = rank
            doc_data[doc_id] = {
                "content": result.get("content", ""),
                "metadata": result.get("metadata", {}),
                "vector_score": result.get("score", 0.0),
                "keyword_score": 0.0,
            }
        
        # Process keyword results
        for rank, (result, norm_score) in enumerate(zip(keyword_results, keyword_scores), 1):
            doc_id = result.get("id", "")
            keyword_contribution = self.config.keyword_weight * norm_score
            keyword_ranks[doc_id] = rank
            
            if doc_id in combined_scores:
                combined_scores[doc_id] += keyword_contribution
                doc_data[doc_id]["keyword_score"] = result.get("bm25_score", 0.0)
            else:
                combined_scores[doc_id] = keyword_contribution
                doc_data[doc_id] = {
                    "content": result.get("content", ""),
                    "metadata": result.get("metadata", {}),
                    "vector_score": 0.0,
                    "keyword_score": result.get("bm25_score", 0.0),
                }
        
        # Sort by combined score
        sorted_ids = sorted(combined_scores.keys(), key=lambda x: combined_scores[x], reverse=True)
        
        # Build results
        results = []
        for doc_id in sorted_ids[:top_k]:
            data = doc_data[doc_id]
            results.append(HybridSearchResult(
                id=doc_id,
                content=data["content"],
                vector_score=data["vector_score"],
                keyword_score=data["keyword_score"],
                final_score=combined_scores[doc_id],
                vector_rank=vector_ranks.get(doc_id, 0),
                keyword_rank=keyword_ranks.get(doc_id, 0),
                metadata=data["metadata"],
            ))
        
        return results
    
    def _normalize_scores(self, scores: List[float]) -> List[float]:
        """Normalize scores to [0, 1] range."""
        if not scores:
            return []
        
        min_score = min(scores)
        max_score = max(scores)
        
        if max_score == min_score:
            return [1.0] * len(scores)
        
        return [(s - min_score) / (max_score - min_score) for s in scores]
    
    def _convert_vector_only(
        self,
        vector_results: List[Dict[str, Any]],
        top_k: int,
    ) -> List[HybridSearchResult]:
        """Convert vector-only results to hybrid format."""
        results = []
        for rank, result in enumerate(vector_results[:top_k], 1):
            results.append(HybridSearchResult(
                id=result.get("id", ""),
                content=result.get("content", ""),
                vector_score=result.get("score", 0.0),
                keyword_score=0.0,
                final_score=result.get("score", 0.0),
                vector_rank=rank,
                keyword_rank=0,
                metadata=result.get("metadata", {}),
            ))
        return results
    
    def clear_index(self):
        """Clear the keyword index."""
        self._bm25_index.clear()
        self._indexed_doc_ids.clear()

