"""
RAG Evaluation Framework using RAGAs.

Provides production-ready evaluation for:
- Retrieval quality (precision, recall, relevancy)
- Answer quality (faithfulness, correctness)
- End-to-end RAG performance

Metrics:
- Faithfulness: Measures if the answer is grounded in the context
- Answer Relevancy: Measures how relevant the answer is to the question
- Context Precision: Measures if retrieved context is relevant
- Context Recall: Measures if context contains all needed info
- Answer Correctness: Compares answer to ground truth (if available)
"""

import logging
import asyncio
import time
import json
from typing import List, Optional, Dict, Any, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)


# Check if RAGAs is available
RAGAS_AVAILABLE = False
try:
    from ragas import evaluate
    from ragas.metrics import (
        faithfulness,
        answer_relevancy,
        context_precision,
        context_recall,
    )
    from ragas.dataset_schema import SingleTurnSample
    RAGAS_AVAILABLE = True
    logger.info("✅ RAGAs available for evaluation")
except ImportError:
    logger.info("ℹ️ RAGAs not installed - using built-in evaluation metrics")


@dataclass
class EvaluationConfig:
    """Configuration for RAG evaluation."""
    # Metrics to compute
    compute_faithfulness: bool = True
    compute_relevancy: bool = True
    compute_precision: bool = True
    compute_recall: bool = True
    
    # LLM for evaluation (RAGAs uses LLM for some metrics)
    llm_model: str = "gpt-4o-mini"
    embedding_model: str = "all-MiniLM-L6-v2"
    
    # Evaluation settings
    batch_size: int = 10
    timeout_seconds: float = 300.0
    
    # Output settings
    save_results: bool = True
    output_dir: str = "evaluation_results"


@dataclass
class EvaluationSample:
    """A single evaluation sample."""
    question: str
    answer: str
    contexts: List[str]
    ground_truth: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class EvaluationMetrics:
    """Computed evaluation metrics for a sample."""
    faithfulness: Optional[float] = None
    answer_relevancy: Optional[float] = None
    context_precision: Optional[float] = None
    context_recall: Optional[float] = None
    answer_correctness: Optional[float] = None
    
    # Additional custom metrics
    context_utilization: Optional[float] = None  # How much context was used
    response_time_ms: Optional[float] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "faithfulness": self.faithfulness,
            "answer_relevancy": self.answer_relevancy,
            "context_precision": self.context_precision,
            "context_recall": self.context_recall,
            "answer_correctness": self.answer_correctness,
            "context_utilization": self.context_utilization,
            "response_time_ms": self.response_time_ms,
        }
    
    @property
    def avg_score(self) -> float:
        """Calculate average of all available metrics."""
        scores = [
            v for v in [
                self.faithfulness,
                self.answer_relevancy,
                self.context_precision,
                self.context_recall,
            ]
            if v is not None
        ]
        return sum(scores) / len(scores) if scores else 0.0


@dataclass
class EvaluationResult:
    """Result of evaluating a single sample."""
    sample: EvaluationSample
    metrics: EvaluationMetrics
    success: bool = True
    error: Optional[str] = None


@dataclass
class EvaluationDataset:
    """A dataset for RAG evaluation."""
    samples: List[EvaluationSample]
    name: str = "rag_eval_dataset"
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def __len__(self) -> int:
        return len(self.samples)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "created_at": self.created_at,
            "sample_count": len(self.samples),
            "samples": [
                {
                    "question": s.question,
                    "answer": s.answer,
                    "contexts": s.contexts,
                    "ground_truth": s.ground_truth,
                    "metadata": s.metadata,
                }
                for s in self.samples
            ],
        }
    
    def save(self, filepath: str):
        """Save dataset to JSON file."""
        Path(filepath).parent.mkdir(parents=True, exist_ok=True)
        with open(filepath, "w") as f:
            json.dump(self.to_dict(), f, indent=2)
        logger.info(f"💾 Saved evaluation dataset to {filepath}")
    
    @classmethod
    def load(cls, filepath: str) -> "EvaluationDataset":
        """Load dataset from JSON file."""
        with open(filepath, "r") as f:
            data = json.load(f)
        
        samples = [
            EvaluationSample(
                question=s["question"],
                answer=s["answer"],
                contexts=s["contexts"],
                ground_truth=s.get("ground_truth"),
                metadata=s.get("metadata", {}),
            )
            for s in data["samples"]
        ]
        
        return cls(
            samples=samples,
            name=data.get("name", "loaded_dataset"),
            created_at=data.get("created_at", datetime.now().isoformat()),
        )


class RAGEvaluator:
    """
    Production-ready RAG evaluation using RAGAs metrics.
    
    Provides:
    - Faithfulness evaluation (is answer grounded in context?)
    - Answer relevancy (is answer relevant to question?)
    - Context precision (are retrieved chunks relevant?)
    - Context recall (does context have all needed info?)
    - Custom metrics for response time, context utilization
    """
    
    def __init__(self, config: Optional[EvaluationConfig] = None):
        self.config = config or EvaluationConfig()
        self._llm = None
        self._embeddings = None
    
    def _init_models(self):
        """Initialize models for evaluation."""
        if self._llm is not None:
            return
        
        try:
            from langchain_openai import ChatOpenAI, OpenAIEmbeddings
            import os
            
            api_key = os.getenv("OPENAI_API_KEY")
            if api_key and not api_key.startswith("your-"):
                self._llm = ChatOpenAI(model=self.config.llm_model, api_key=api_key)
                self._embeddings = OpenAIEmbeddings(api_key=api_key)
                logger.info("✅ Initialized evaluation models")
        except Exception as e:
            logger.warning(f"Could not initialize evaluation models: {e}")
    
    async def evaluate_sample(
        self,
        sample: EvaluationSample,
    ) -> EvaluationResult:
        """
        Evaluate a single RAG sample.
        
        Args:
            sample: The evaluation sample
            
        Returns:
            EvaluationResult with computed metrics
        """
        metrics = EvaluationMetrics()
        
        try:
            if RAGAS_AVAILABLE:
                metrics = await self._evaluate_with_ragas(sample)
            else:
                metrics = await self._evaluate_builtin(sample)
            
            return EvaluationResult(
                sample=sample,
                metrics=metrics,
                success=True,
            )
            
        except Exception as e:
            logger.error(f"Evaluation failed: {e}")
            return EvaluationResult(
                sample=sample,
                metrics=metrics,
                success=False,
                error=str(e),
            )
    
    async def _evaluate_with_ragas(
        self,
        sample: EvaluationSample,
    ) -> EvaluationMetrics:
        """Evaluate using RAGAs metrics."""
        self._init_models()
        
        # Build metrics list
        metrics_to_compute = []
        if self.config.compute_faithfulness:
            metrics_to_compute.append(faithfulness)
        if self.config.compute_relevancy:
            metrics_to_compute.append(answer_relevancy)
        if self.config.compute_precision:
            metrics_to_compute.append(context_precision)
        if self.config.compute_recall and sample.ground_truth:
            metrics_to_compute.append(context_recall)
        
        if not metrics_to_compute:
            return self._evaluate_builtin_sync(sample)
        
        try:
            # Create RAGAs sample
            ragas_sample = SingleTurnSample(
                user_input=sample.question,
                response=sample.answer,
                retrieved_contexts=sample.contexts,
                reference=sample.ground_truth,
            )
            
            # Run evaluation
            result = evaluate(
                dataset=[ragas_sample],
                metrics=metrics_to_compute,
                llm=self._llm,
                embeddings=self._embeddings,
            )
            
            # Extract metrics
            metrics = EvaluationMetrics(
                faithfulness=result.get("faithfulness"),
                answer_relevancy=result.get("answer_relevancy"),
                context_precision=result.get("context_precision"),
                context_recall=result.get("context_recall"),
            )
            
            return metrics
            
        except Exception as e:
            logger.warning(f"RAGAs evaluation failed: {e}, using built-in metrics")
            return await self._evaluate_builtin(sample)
    
    async def _evaluate_builtin(
        self,
        sample: EvaluationSample,
    ) -> EvaluationMetrics:
        """
        Built-in evaluation metrics when RAGAs is not available.
        
        Uses simple heuristics and text similarity measures.
        """
        return self._evaluate_builtin_sync(sample)
    
    def _evaluate_builtin_sync(
        self,
        sample: EvaluationSample,
    ) -> EvaluationMetrics:
        """Synchronous built-in evaluation."""
        metrics = EvaluationMetrics()
        
        # Context utilization: How much of the answer overlaps with context
        metrics.context_utilization = self._compute_context_utilization(
            sample.answer, sample.contexts
        )
        
        # Simple faithfulness: Word overlap between answer and context
        metrics.faithfulness = self._compute_simple_faithfulness(
            sample.answer, sample.contexts
        )
        
        # Answer relevancy: Keyword overlap with question
        metrics.answer_relevancy = self._compute_answer_relevancy(
            sample.question, sample.answer
        )
        
        # Context precision: Assumes all contexts are relevant (rough estimate)
        if sample.contexts:
            metrics.context_precision = self._estimate_context_precision(
                sample.question, sample.contexts
            )
        
        return metrics
    
    def _compute_context_utilization(
        self,
        answer: str,
        contexts: List[str],
    ) -> float:
        """
        Compute how much of the context was used in the answer.
        
        Returns a score between 0 and 1.
        """
        if not contexts or not answer:
            return 0.0
        
        answer_words = set(answer.lower().split())
        context_words = set()
        for ctx in contexts:
            context_words.update(ctx.lower().split())
        
        if not answer_words:
            return 0.0
        
        overlap = answer_words & context_words
        return len(overlap) / len(answer_words)
    
    def _compute_simple_faithfulness(
        self,
        answer: str,
        contexts: List[str],
    ) -> float:
        """
        Simple faithfulness check: What fraction of answer sentences
        have word overlap with context?
        """
        if not contexts or not answer:
            return 0.0
        
        # Split into sentences (simple split)
        import re
        sentences = re.split(r'[.!?]+', answer)
        sentences = [s.strip() for s in sentences if s.strip()]
        
        if not sentences:
            return 0.0
        
        # Combine all context
        all_context = ' '.join(contexts).lower()
        context_words = set(all_context.split())
        
        # Check each sentence
        faithful_sentences = 0
        for sentence in sentences:
            sentence_words = set(sentence.lower().split())
            overlap = sentence_words & context_words
            # Consider faithful if >50% word overlap
            if len(overlap) / max(len(sentence_words), 1) > 0.5:
                faithful_sentences += 1
        
        return faithful_sentences / len(sentences)
    
    def _compute_answer_relevancy(
        self,
        question: str,
        answer: str,
    ) -> float:
        """
        Simple relevancy check: Word overlap between question and answer.
        """
        if not question or not answer:
            return 0.0
        
        # Extract question keywords (skip common words)
        stopwords = {
            "what", "when", "where", "who", "why", "how", "is", "are",
            "the", "a", "an", "in", "on", "at", "to", "for", "of", "and",
            "or", "can", "could", "would", "should", "do", "does", "did",
        }
        
        question_words = set(question.lower().split()) - stopwords
        answer_words = set(answer.lower().split()) - stopwords
        
        if not question_words:
            return 0.5  # Neutral if no keywords
        
        overlap = question_words & answer_words
        return min(len(overlap) / len(question_words), 1.0)
    
    def _estimate_context_precision(
        self,
        question: str,
        contexts: List[str],
    ) -> float:
        """
        Estimate context precision: How relevant are the contexts?
        """
        if not contexts or not question:
            return 0.0
        
        question_words = set(question.lower().split())
        
        relevant_count = 0
        for ctx in contexts:
            ctx_words = set(ctx.lower().split())
            overlap = question_words & ctx_words
            if len(overlap) / max(len(question_words), 1) > 0.2:
                relevant_count += 1
        
        return relevant_count / len(contexts)
    
    async def evaluate_dataset(
        self,
        dataset: EvaluationDataset,
    ) -> Dict[str, Any]:
        """
        Evaluate an entire dataset.
        
        Args:
            dataset: The evaluation dataset
            
        Returns:
            Dictionary with aggregate metrics and individual results
        """
        start_time = time.time()
        results = []
        
        # Process in batches
        for i in range(0, len(dataset.samples), self.config.batch_size):
            batch = dataset.samples[i:i + self.config.batch_size]
            
            tasks = [self.evaluate_sample(sample) for sample in batch]
            batch_results = await asyncio.gather(*tasks, return_exceptions=True)
            
            for result in batch_results:
                if isinstance(result, Exception):
                    logger.error(f"Sample evaluation failed: {result}")
                else:
                    results.append(result)
            
            logger.info(f"📊 Evaluated batch {i // self.config.batch_size + 1}")
        
        # Compute aggregate metrics
        aggregate = self._compute_aggregate_metrics(results)
        
        total_time = time.time() - start_time
        
        return {
            "dataset_name": dataset.name,
            "sample_count": len(dataset.samples),
            "successful_evaluations": sum(1 for r in results if r.success),
            "aggregate_metrics": aggregate,
            "total_time_seconds": total_time,
            "individual_results": [
                {
                    "question": r.sample.question[:100],
                    "metrics": r.metrics.to_dict(),
                    "success": r.success,
                    "error": r.error,
                }
                for r in results
            ],
        }
    
    def _compute_aggregate_metrics(
        self,
        results: List[EvaluationResult],
    ) -> Dict[str, float]:
        """Compute aggregate metrics across all results."""
        successful = [r for r in results if r.success]
        
        if not successful:
            return {}
        
        metrics = {
            "faithfulness": [],
            "answer_relevancy": [],
            "context_precision": [],
            "context_recall": [],
            "context_utilization": [],
        }
        
        for r in successful:
            m = r.metrics
            if m.faithfulness is not None:
                metrics["faithfulness"].append(m.faithfulness)
            if m.answer_relevancy is not None:
                metrics["answer_relevancy"].append(m.answer_relevancy)
            if m.context_precision is not None:
                metrics["context_precision"].append(m.context_precision)
            if m.context_recall is not None:
                metrics["context_recall"].append(m.context_recall)
            if m.context_utilization is not None:
                metrics["context_utilization"].append(m.context_utilization)
        
        aggregate = {}
        for name, values in metrics.items():
            if values:
                aggregate[f"avg_{name}"] = sum(values) / len(values)
                aggregate[f"min_{name}"] = min(values)
                aggregate[f"max_{name}"] = max(values)
        
        return aggregate
    
    def save_results(
        self,
        results: Dict[str, Any],
        filename: Optional[str] = None,
    ):
        """Save evaluation results to file."""
        output_dir = Path(self.config.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"eval_results_{timestamp}.json"
        
        filepath = output_dir / filename
        with open(filepath, "w") as f:
            json.dump(results, f, indent=2, default=str)
        
        logger.info(f"💾 Saved evaluation results to {filepath}")


def create_evaluation_dataset(
    qa_pairs: List[Dict[str, Any]],
    name: str = "custom_dataset",
) -> EvaluationDataset:
    """
    Create an evaluation dataset from QA pairs.
    
    Args:
        qa_pairs: List of dicts with 'question', 'answer', 'contexts', and optional 'ground_truth'
        name: Dataset name
        
    Returns:
        EvaluationDataset
    """
    samples = [
        EvaluationSample(
            question=qa["question"],
            answer=qa["answer"],
            contexts=qa.get("contexts", []),
            ground_truth=qa.get("ground_truth"),
            metadata=qa.get("metadata", {}),
        )
        for qa in qa_pairs
    ]
    
    return EvaluationDataset(samples=samples, name=name)


async def run_evaluation(
    pipeline,  # IntelliBooksPipeline instance
    test_questions: List[str],
    config: Optional[EvaluationConfig] = None,
) -> Dict[str, Any]:
    """
    Run evaluation on a RAG pipeline with test questions.
    
    Args:
        pipeline: The RAG pipeline to evaluate
        test_questions: List of test questions
        config: Evaluation configuration
        
    Returns:
        Evaluation results
    """
    evaluator = RAGEvaluator(config)
    samples = []
    
    # Generate answers for each question
    for question in test_questions:
        try:
            response = await pipeline.query(question)
            
            samples.append(EvaluationSample(
                question=question,
                answer=response.answer,
                contexts=[s["content_preview"] for s in response.sources],
                metadata={
                    "response_time_ms": response.processing_time_ms,
                    "confidence": response.confidence,
                },
            ))
        except Exception as e:
            logger.error(f"Query failed for '{question}': {e}")
    
    # Create dataset and evaluate
    dataset = EvaluationDataset(samples=samples, name="pipeline_evaluation")
    results = await evaluator.evaluate_dataset(dataset)
    
    return results

