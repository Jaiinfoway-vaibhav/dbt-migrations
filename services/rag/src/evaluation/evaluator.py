"""
RAG Evaluator

High-level interface for running RAG evaluation benchmarks.
Supports both custom evaluation metrics and MLflow GenAI evaluation.
"""

import json
import asyncio
from dataclasses import dataclass
from typing import List, Dict, Any, Optional, Callable
from pathlib import Path
import time
import logging

from .metrics import RAGMetrics, EvaluationResult

logger = logging.getLogger(__name__)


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

        result_dict = {
            "dataset": dataset.name,
            "config": {
                "top_k": top_k,
                "total_queries": len(dataset.queries),
            },
            "summary": self.metrics.get_summary(),
            "results": results,
        }
        
        # Log evaluation to MLflow
        try:
            from services.shared.mlflow_config import init_mlflow, is_mlflow_enabled
            from services.shared.mlflow_utils import log_rag_evaluation
            
            # Initialize MLflow if not already done
            init_mlflow()
            
            if is_mlflow_enabled():
                # Extract RAG configuration (if available from pipeline)
                rag_config = {
                    "top_k": top_k,
                    "dataset_name": dataset.name,
                    "total_queries": len(dataset.queries),
                }
                
                # Try to get additional config from pipeline
                if self.pipeline:
                    if hasattr(self.pipeline, "embedding_model"):
                        rag_config["embedding_model"] = getattr(self.pipeline, "embedding_model", "unknown")
                    if hasattr(self.pipeline, "chunk_size"):
                        rag_config["chunk_size"] = getattr(self.pipeline, "chunk_size", None)
                
                # Log evaluation
                mlflow_run_id = log_rag_evaluation(
                    evaluation_result=result_dict["summary"],
                    config=rag_config,
                    dataset_name=dataset.name,
                )
                if mlflow_run_id:
                    print(f"📊 Logged RAG evaluation to MLflow: run_id={mlflow_run_id}")
        except Exception as e:
            print(f"Warning: Failed to log evaluation to MLflow: {e}")
        
        return result_dict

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

        # Log benchmark to MLflow
        try:
            from services.shared.mlflow_config import init_mlflow, is_mlflow_enabled
            from services.shared.mlflow_utils import mlflow_run_context
            import mlflow
            
            # Initialize MLflow if not already done
            init_mlflow()
            
            if is_mlflow_enabled():
                # Create benchmark experiment run
                with mlflow_run_context(
                    run_name=f"rag_benchmark_{int(time.time())}",
                    params={
                        "top_k": top_k,
                        "datasets_count": len(datasets),
                        "datasets": [d.name for d in datasets],
                    },
                    tags={
                        "evaluation_type": "rag_benchmark",
                    },
                ) as run:
                    if run:
                        # Log aggregate metrics
                        aggregate = benchmark_results.get("aggregate", {})
                        if aggregate:
                            metrics_to_log = {}
                            for metric in ["avg_relevance", "avg_answer_quality", "avg_precision", "avg_recall", "avg_mrr"]:
                                if metric in aggregate:
                                    metrics_to_log[metric] = aggregate[metric]
                            
                            # Log latency metrics
                            latency_stats = aggregate.get("latency_stats", {})
                            if latency_stats:
                                if "p50" in latency_stats:
                                    metrics_to_log["latency_p50_ms"] = latency_stats["p50"]
                                if "p95" in latency_stats:
                                    metrics_to_log["latency_p95_ms"] = latency_stats["p95"]
                                if "p99" in latency_stats:
                                    metrics_to_log["latency_p99_ms"] = latency_stats["p99"]
                            
                            if metrics_to_log:
                                mlflow.log_metrics(metrics_to_log)
                        
                        # Store benchmark results as artifact
                        if output_path:
                            mlflow.log_artifact(output_path, "benchmark_results")
                        else:
                            # Create temporary file for artifact
                            import tempfile
                            with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
                                json.dump(benchmark_results, f, indent=2, default=str)
                                mlflow.log_artifact(f.name, "benchmark_results")
                        
                        print(f"📊 Logged benchmark to MLflow: run_id={run.info.run_id if run else 'unknown'}")
        except Exception as e:
            print(f"Warning: Failed to log benchmark to MLflow: {e}")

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


    def evaluate_with_mlflow_genai(
        self,
        dataset: List[Dict[str, Any]],
        top_k: int = 5,
        scorers: Optional[List] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Evaluate RAG pipeline using MLflow GenAI evaluation API.

        This method uses mlflow.genai.evaluate() for systematic evaluation
        with built-in LLM-as-a-Judge scorers. Results are automatically
        logged to MLflow.

        Args:
            dataset: MLflow GenAI dataset format: [
                {"inputs": {"question": "..."}, "expectations": {"expected_response": "..."}},
                ...
            ]
            top_k: Number of documents to retrieve
            scorers: Optional list of MLflow scorers (default: Correctness, Guidelines)

        Returns:
            Evaluation results dictionary if successful, None otherwise

        Note: This method runs synchronously and is intended for use in
        background workers, not during user request handling.
        """
        try:
            from services.shared.mlflow_config import init_mlflow, is_mlflow_enabled
            import mlflow

            if not is_mlflow_enabled():
                logger.warning("MLflow not enabled, skipping GenAI evaluation")
                return None

            init_mlflow()

            if not self.pipeline:
                logger.error("RAG pipeline not available for evaluation")
                return None

            # Create predict_fn wrapper for RAG pipeline
            # MLflow GenAI evaluate expects a synchronous function
            # Note: This runs in background workers (separate processes),
            # so we can use asyncio.run() directly
            async def _async_query(question: str) -> str:
                """Async helper to run RAG pipeline query."""
                try:
                    if hasattr(self.pipeline, "aquery"):
                        result = await self.pipeline.aquery(question, top_k=top_k)
                    elif hasattr(self.pipeline, "query"):
                        if asyncio.iscoroutinefunction(self.pipeline.query):
                            result = await self.pipeline.query(question, top_k=top_k)
                        else:
                            result = self.pipeline.query(question, top_k=top_k)
                    else:
                        logger.error("RAG pipeline does not have query/aquery method")
                        return ""

                    # Extract answer from result
                    if hasattr(result, "answer"):
                        return result.answer
                    elif isinstance(result, dict):
                        return result.get("answer", "")
                    else:
                        return str(result)
                except Exception as e:
                    logger.error(f"Error in async query: {e}")
                    return f"Error: {str(e)}"

            def predict_fn(inputs: Dict[str, Any]) -> str:
                """Predict function for MLflow GenAI evaluation."""
                # Handle both dict and string inputs
                if isinstance(inputs, dict):
                    question = inputs.get("question", "")
                else:
                    question = str(inputs)

                if not question:
                    return ""

                # Run async query using asyncio.run() (safe in background workers)
                try:
                    return asyncio.run(_async_query(question))
                except Exception as e:
                    logger.error(f"Error in predict_fn: {e}")
                    return f"Error: {str(e)}"

            # Set up default scorers if not provided
            if scorers is None:
                try:
                    from services.shared.mlflow.genai.scorers import Correctness, Guidelines
                    scorers = [
                        Correctness(),
                        Guidelines(
                            name="relevance",
                            guidelines="The answer should be relevant to the question",
                        ),
                    ]
                except ImportError:
                    logger.warning("MLflow GenAI scorers not available")
                    return None

            # Run MLflow GenAI evaluation
            logger.info(f"Running MLflow GenAI evaluation on {len(dataset)} items")
            results = mlflow.genai.evaluate(
                data=dataset,
                predict_fn=predict_fn,
                scorers=scorers,
            )

            logger.info("MLflow GenAI evaluation completed")
            return {
                "results": results,
                "dataset_size": len(dataset),
                "top_k": top_k,
            }

        except Exception as e:
            logger.error(f"Failed to run MLflow GenAI evaluation: {e}")
            return None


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
