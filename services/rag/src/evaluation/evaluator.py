"""
RAG Evaluator

High-level interface for running RAG evaluation benchmarks.
"""

import json
import asyncio
from dataclasses import dataclass
from typing import List, Dict, Any, Optional, Callable, Awaitable
from pathlib import Path
import time

from .metrics import RAGMetrics, EvaluationResult


@dataclass
class EvaluationDataset:
    """A dataset for RAG evaluation."""
    name: str
    queries: List[str]
    expected_answers: Optional[List[str]] = None
    expected_docs: Optional[List[List[str]]] = None
    metadata: Optional[Dict[str, Any]] = None

    @classmethod
    def from_json(cls, path: str) -> "EvaluationDataset":
        """Load dataset from JSON file."""
        with open(path, "r") as f:
            data = json.load(f)

        return cls(
            name=data.get("name", Path(path).stem),
            queries=data["queries"],
            expected_answers=data.get("expected_answers"),
            expected_docs=data.get("expected_docs"),
            metadata=data.get("metadata"),
        )

    def to_json(self, path: str):
        """Save dataset to JSON file."""
        data = {
            "name": self.name,
            "queries": self.queries,
            "expected_answers": self.expected_answers,
            "expected_docs": self.expected_docs,
            "metadata": self.metadata,
        }
        with open(path, "w") as f:
            json.dump(data, f, indent=2)


class RAGEvaluator:
    """
    Evaluator for running RAG pipeline benchmarks.
    """

    def __init__(
        self,
        rag_pipeline=None,
        embedding_service=None,
        llm_client=None,
    ):
        """
        Initialize evaluator.

        Args:
            rag_pipeline: The RAG pipeline to evaluate (must have query/search methods)
            embedding_service: Optional embedding service for relevance scoring
            llm_client: Optional LLM client for answer quality scoring
        """
        self.pipeline = rag_pipeline
        self.metrics = RAGMetrics(embedding_service, llm_client)

    async def evaluate_query(
        self,
        query: str,
        expected_docs: Optional[List[str]] = None,
        expected_answer: Optional[str] = None,
        top_k: int = 5,
    ) -> EvaluationResult:
        """
        Evaluate a single query.
        """
        start_time = time.time()

        # Run the RAG pipeline
        if self.pipeline:
            try:
                # Try async query first
                if hasattr(self.pipeline, "aquery"):
                    result = await self.pipeline.aquery(query, top_k=top_k)
                elif hasattr(self.pipeline, "query"):
                    result = self.pipeline.query(query, top_k=top_k)
                else:
                    # Assume search + answer generation
                    search_result = await self.pipeline.search(query, top_k=top_k)
                    result = {
                        "chunks": search_result.get("chunks", []),
                        "answer": search_result.get("answer", ""),
                    }

                retrieved_docs = [
                    chunk.get("content", str(chunk))
                    for chunk in result.get("chunks", [])
                ]
                answer = result.get("answer", "")

            except Exception as e:
                print(f"Error running pipeline: {e}")
                retrieved_docs = []
                answer = None
        else:
            retrieved_docs = []
            answer = None

        latency_ms = (time.time() - start_time) * 1000

        # Run evaluation
        return self.metrics.evaluate(
            query=query,
            retrieved_docs=retrieved_docs,
            answer=answer,
            expected_docs=expected_docs,
            expected_answer=expected_answer,
            latency_ms=latency_ms,
            k=top_k,
        )

    async def evaluate_dataset(
        self,
        dataset: EvaluationDataset,
        top_k: int = 5,
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> Dict[str, Any]:
        """
        Evaluate the pipeline on a dataset.

        Args:
            dataset: The evaluation dataset
            top_k: Number of documents to retrieve
            progress_callback: Optional callback for progress updates

        Returns:
            Dictionary with evaluation results and summary
        """
        self.metrics.reset()
        results = []

        for i, query in enumerate(dataset.queries):
            expected_docs = (
                dataset.expected_docs[i]
                if dataset.expected_docs and i < len(dataset.expected_docs)
                else None
            )
            expected_answer = (
                dataset.expected_answers[i]
                if dataset.expected_answers and i < len(dataset.expected_answers)
                else None
            )

            result = await self.evaluate_query(
                query=query,
                expected_docs=expected_docs,
                expected_answer=expected_answer,
                top_k=top_k,
            )
            results.append(result.to_dict())

            if progress_callback:
                progress_callback(i + 1, len(dataset.queries))

        return {
            "dataset": dataset.name,
            "config": {
                "top_k": top_k,
                "total_queries": len(dataset.queries),
            },
            "summary": self.metrics.get_summary(),
            "results": results,
        }

    async def run_benchmark(
        self,
        datasets: List[EvaluationDataset],
        top_k: int = 5,
        output_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Run benchmark across multiple datasets.

        Args:
            datasets: List of evaluation datasets
            top_k: Number of documents to retrieve
            output_path: Optional path to save results

        Returns:
            Comprehensive benchmark results
        """
        benchmark_results = {
            "timestamp": time.time(),
            "config": {
                "top_k": top_k,
            },
            "datasets": [],
        }

        for dataset in datasets:
            print(f"Evaluating dataset: {dataset.name}")
            result = await self.evaluate_dataset(dataset, top_k)
            benchmark_results["datasets"].append(result)

        # Aggregate summary
        benchmark_results["aggregate"] = self._aggregate_results(
            benchmark_results["datasets"]
        )

        if output_path:
            with open(output_path, "w") as f:
                json.dump(benchmark_results, f, indent=2, default=str)

        return benchmark_results

    def _aggregate_results(self, dataset_results: List[Dict]) -> Dict[str, Any]:
        """Aggregate results across datasets."""
        if not dataset_results:
            return {}

        metrics_to_aggregate = [
            "avg_relevance",
            "avg_answer_quality",
            "avg_precision",
            "avg_recall",
            "avg_mrr",
        ]

        aggregated = {}
        for metric in metrics_to_aggregate:
            values = [
                r["summary"].get(metric)
                for r in dataset_results
                if r["summary"].get(metric) is not None
            ]
            if values:
                aggregated[metric] = sum(values) / len(values)

        # Aggregate latencies
        all_latencies = []
        for r in dataset_results:
            latency_stats = r["summary"].get("latency_stats", {})
            if "total" in latency_stats:
                all_latencies.append(latency_stats["total"]["mean_ms"])

        if all_latencies:
            aggregated["avg_latency_ms"] = sum(all_latencies) / len(all_latencies)

        aggregated["total_queries"] = sum(
            r["config"]["total_queries"] for r in dataset_results
        )

        return aggregated


# Example datasets for common RAG evaluation
def create_sample_dataset() -> EvaluationDataset:
    """Create a sample evaluation dataset."""
    return EvaluationDataset(
        name="sample_rag_eval",
        queries=[
            "What is machine learning?",
            "How does natural language processing work?",
            "Explain the concept of neural networks.",
            "What are the applications of AI in healthcare?",
            "How do recommendation systems work?",
        ],
        expected_answers=[
            "Machine learning is a subset of AI that enables systems to learn from data.",
            "NLP uses computational techniques to process and understand human language.",
            "Neural networks are computing systems inspired by biological neural networks.",
            "AI in healthcare is used for diagnosis, drug discovery, and personalized treatment.",
            "Recommendation systems analyze user behavior to suggest relevant items.",
        ],
        metadata={
            "domain": "AI/ML",
            "difficulty": "basic",
        },
    )
