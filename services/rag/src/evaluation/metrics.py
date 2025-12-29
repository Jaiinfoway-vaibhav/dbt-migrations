"""
RAG Evaluation Metrics

Implements various metrics for evaluating RAG pipeline performance.
"""

import time
import numpy as np
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from collections import defaultdict


@dataclass
class EvaluationResult:
    """Result of an evaluation run."""
    query: str
    retrieved_docs: List[str]
    answer: Optional[str]
    expected_docs: Optional[List[str]] = None
    expected_answer: Optional[str] = None

    # Computed metrics
    relevance_scores: List[float] = field(default_factory=list)
    answer_quality_score: Optional[float] = None
    precision: Optional[float] = None
    recall: Optional[float] = None
    mrr: Optional[float] = None
    latency_ms: Optional[float] = None

    # Metadata
    timestamp: float = field(default_factory=time.time)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "query": self.query,
            "retrieved_count": len(self.retrieved_docs),
            "answer_length": len(self.answer) if self.answer else 0,
            "avg_relevance": np.mean(self.relevance_scores) if self.relevance_scores else None,
            "answer_quality": self.answer_quality_score,
            "precision": self.precision,
            "recall": self.recall,
            "mrr": self.mrr,
            "latency_ms": self.latency_ms,
            "timestamp": self.timestamp,
            "metadata": self.metadata,
        }


class RelevanceScorer:
    """
    Scores the relevance of retrieved documents to a query.
    Uses semantic similarity between query and document embeddings.
    """

    def __init__(self, embedding_service=None):
        """
        Initialize with optional embedding service.
        Falls back to keyword matching if no embedding service provided.
        """
        self.embedding_service = embedding_service

    def score(self, query: str, documents: List[str]) -> List[float]:
        """
        Score relevance of each document to the query.
        Returns list of scores between 0 and 1.
        """
        if not documents:
            return []

        if self.embedding_service:
            return self._score_with_embeddings(query, documents)
        return self._score_with_keywords(query, documents)

    def _score_with_embeddings(self, query: str, documents: List[str]) -> List[float]:
        """Score using semantic similarity."""
        try:
            query_embedding = self.embedding_service.encode_single(query)
            doc_embeddings = self.embedding_service.encode(documents)

            # Cosine similarity
            similarities = np.dot(doc_embeddings, query_embedding) / (
                np.linalg.norm(doc_embeddings, axis=1) * np.linalg.norm(query_embedding)
            )

            # Normalize to 0-1 range
            return [(s + 1) / 2 for s in similarities]
        except Exception:
            return self._score_with_keywords(query, documents)

    def _score_with_keywords(self, query: str, documents: List[str]) -> List[float]:
        """Fallback: score using keyword overlap."""
        query_words = set(query.lower().split())
        scores = []

        for doc in documents:
            doc_words = set(doc.lower().split())
            if not doc_words:
                scores.append(0.0)
                continue

            overlap = len(query_words & doc_words)
            score = overlap / max(len(query_words), len(doc_words))
            scores.append(min(1.0, score))

        return scores


class AnswerQualityScorer:
    """
    Scores the quality of generated answers.
    Can use LLM-based evaluation or heuristics.
    """

    def __init__(self, llm_client=None):
        """Initialize with optional LLM client for evaluation."""
        self.llm_client = llm_client

    def score(
        self,
        question: str,
        answer: str,
        context: List[str],
        reference_answer: Optional[str] = None
    ) -> float:
        """
        Score answer quality on a scale of 0 to 1.

        Considers:
        - Relevance to question
        - Grounding in context
        - Coherence and fluency
        - Comparison to reference (if provided)
        """
        if not answer:
            return 0.0

        scores = []

        # Heuristic scores
        scores.append(self._score_length(answer))
        scores.append(self._score_question_coverage(question, answer))
        scores.append(self._score_context_grounding(answer, context))

        if reference_answer:
            scores.append(self._score_reference_similarity(answer, reference_answer))

        return float(np.mean(scores))

    def _score_length(self, answer: str) -> float:
        """Score based on answer length (not too short, not too long)."""
        word_count = len(answer.split())

        if word_count < 10:
            return word_count / 10
        elif word_count > 500:
            return max(0.5, 1 - (word_count - 500) / 1000)
        return 1.0

    def _score_question_coverage(self, question: str, answer: str) -> float:
        """Score how well the answer addresses the question."""
        question_words = set(question.lower().split()) - {'what', 'how', 'why', 'when', 'where', 'who', 'is', 'are', 'the', 'a', 'an'}
        answer_lower = answer.lower()

        covered = sum(1 for word in question_words if word in answer_lower)
        return covered / max(len(question_words), 1)

    def _score_context_grounding(self, answer: str, context: List[str]) -> float:
        """Score how well the answer is grounded in the context."""
        if not context:
            return 0.5  # Neutral if no context

        combined_context = " ".join(context).lower()
        answer_words = set(answer.lower().split())

        grounded = sum(1 for word in answer_words if word in combined_context and len(word) > 3)
        return min(1.0, grounded / max(len(answer_words) * 0.3, 1))

    def _score_reference_similarity(self, answer: str, reference: str) -> float:
        """Score similarity to reference answer."""
        answer_words = set(answer.lower().split())
        reference_words = set(reference.lower().split())

        intersection = len(answer_words & reference_words)
        union = len(answer_words | reference_words)

        return intersection / max(union, 1)


class RetrievalMetrics:
    """
    Computes standard information retrieval metrics.
    """

    @staticmethod
    def precision_at_k(retrieved: List[str], relevant: List[str], k: int) -> float:
        """
        Precision@K: proportion of retrieved docs that are relevant.
        """
        if k <= 0 or not retrieved:
            return 0.0

        retrieved_k = retrieved[:k]
        relevant_set = set(relevant)

        relevant_retrieved = sum(1 for doc in retrieved_k if doc in relevant_set)
        return relevant_retrieved / len(retrieved_k)

    @staticmethod
    def recall_at_k(retrieved: List[str], relevant: List[str], k: int) -> float:
        """
        Recall@K: proportion of relevant docs that were retrieved.
        """
        if not relevant:
            return 1.0  # If no relevant docs, recall is trivially 1

        retrieved_k = set(retrieved[:k])
        relevant_set = set(relevant)

        relevant_retrieved = len(retrieved_k & relevant_set)
        return relevant_retrieved / len(relevant_set)

    @staticmethod
    def mrr(retrieved: List[str], relevant: List[str]) -> float:
        """
        Mean Reciprocal Rank: 1/rank of first relevant result.
        """
        if not relevant:
            return 1.0

        relevant_set = set(relevant)

        for i, doc in enumerate(retrieved):
            if doc in relevant_set:
                return 1.0 / (i + 1)

        return 0.0

    @staticmethod
    def ndcg_at_k(retrieved: List[str], relevance_scores: Dict[str, float], k: int) -> float:
        """
        Normalized Discounted Cumulative Gain at K.
        """
        if not relevance_scores or k <= 0:
            return 0.0

        # DCG
        dcg = 0.0
        for i, doc in enumerate(retrieved[:k]):
            rel = relevance_scores.get(doc, 0)
            dcg += rel / np.log2(i + 2)  # i+2 because log2(1) = 0

        # Ideal DCG
        ideal_rels = sorted(relevance_scores.values(), reverse=True)[:k]
        idcg = sum(rel / np.log2(i + 2) for i, rel in enumerate(ideal_rels))

        return dcg / idcg if idcg > 0 else 0.0


class LatencyTracker:
    """
    Tracks and reports latency metrics for RAG pipeline stages.
    """

    def __init__(self):
        self.latencies: Dict[str, List[float]] = defaultdict(list)

    def record(self, stage: str, latency_ms: float):
        """Record a latency measurement."""
        self.latencies[stage].append(latency_ms)

    def start_timer(self) -> float:
        """Start a timer, returns start time."""
        return time.time()

    def end_timer(self, start_time: float) -> float:
        """End timer and return elapsed time in milliseconds."""
        return (time.time() - start_time) * 1000

    def get_stats(self, stage: Optional[str] = None) -> Dict[str, Dict[str, float]]:
        """Get latency statistics."""
        stages = [stage] if stage else self.latencies.keys()

        stats = {}
        for s in stages:
            if s in self.latencies and self.latencies[s]:
                values = self.latencies[s]
                stats[s] = {
                    "count": len(values),
                    "mean_ms": float(np.mean(values)),
                    "median_ms": float(np.median(values)),
                    "p95_ms": float(np.percentile(values, 95)),
                    "p99_ms": float(np.percentile(values, 99)),
                    "min_ms": float(np.min(values)),
                    "max_ms": float(np.max(values)),
                }

        return stats

    def reset(self, stage: Optional[str] = None):
        """Reset latency records."""
        if stage:
            self.latencies[stage] = []
        else:
            self.latencies.clear()


class RAGMetrics:
    """
    Aggregates all RAG metrics for comprehensive evaluation.
    """

    def __init__(self, embedding_service=None, llm_client=None):
        self.relevance_scorer = RelevanceScorer(embedding_service)
        self.answer_scorer = AnswerQualityScorer(llm_client)
        self.retrieval_metrics = RetrievalMetrics()
        self.latency_tracker = LatencyTracker()
        self.results: List[EvaluationResult] = []

    def evaluate(
        self,
        query: str,
        retrieved_docs: List[str],
        answer: Optional[str] = None,
        expected_docs: Optional[List[str]] = None,
        expected_answer: Optional[str] = None,
        latency_ms: Optional[float] = None,
        k: int = 5,
    ) -> EvaluationResult:
        """
        Run full evaluation on a query-response pair.
        """
        result = EvaluationResult(
            query=query,
            retrieved_docs=retrieved_docs,
            answer=answer,
            expected_docs=expected_docs,
            expected_answer=expected_answer,
            latency_ms=latency_ms,
        )

        # Relevance scores
        result.relevance_scores = self.relevance_scorer.score(query, retrieved_docs)

        # Answer quality
        if answer:
            result.answer_quality_score = self.answer_scorer.score(
                query, answer, retrieved_docs, expected_answer
            )

        # Retrieval metrics (if we have ground truth)
        if expected_docs:
            result.precision = self.retrieval_metrics.precision_at_k(
                retrieved_docs, expected_docs, k
            )
            result.recall = self.retrieval_metrics.recall_at_k(
                retrieved_docs, expected_docs, k
            )
            result.mrr = self.retrieval_metrics.mrr(retrieved_docs, expected_docs)

        # Record
        self.results.append(result)

        if latency_ms:
            self.latency_tracker.record("total", latency_ms)

        return result

    def get_summary(self) -> Dict[str, Any]:
        """Get summary statistics across all evaluations."""
        if not self.results:
            return {"message": "No evaluations recorded"}

        summary = {
            "total_evaluations": len(self.results),
            "avg_relevance": float(np.mean([
                np.mean(r.relevance_scores)
                for r in self.results
                if r.relevance_scores
            ])) if any(r.relevance_scores for r in self.results) else None,
            "avg_answer_quality": float(np.mean([
                r.answer_quality_score
                for r in self.results
                if r.answer_quality_score is not None
            ])) if any(r.answer_quality_score is not None for r in self.results) else None,
            "avg_precision": float(np.mean([
                r.precision
                for r in self.results
                if r.precision is not None
            ])) if any(r.precision is not None for r in self.results) else None,
            "avg_recall": float(np.mean([
                r.recall
                for r in self.results
                if r.recall is not None
            ])) if any(r.recall is not None for r in self.results) else None,
            "avg_mrr": float(np.mean([
                r.mrr
                for r in self.results
                if r.mrr is not None
            ])) if any(r.mrr is not None for r in self.results) else None,
            "latency_stats": self.latency_tracker.get_stats(),
        }

        return summary

    def reset(self):
        """Reset all recorded results."""
        self.results = []
        self.latency_tracker.reset()
