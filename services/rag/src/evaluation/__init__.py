"""
RAG Evaluation Module.

Provides comprehensive evaluation framework using RAGAs metrics:
- Faithfulness: Are answers grounded in the retrieved context?
- Answer Relevancy: Is the answer relevant to the question?
- Context Precision: Are the retrieved chunks relevant?
- Context Recall: Does the context contain all needed information?
"""

from .rag_eval import (
    RAGEvaluator,
    EvaluationConfig,
    EvaluationResult,
    EvaluationMetrics,
    EvaluationDataset,
    create_evaluation_dataset,
    run_evaluation,
)

__all__ = [
    "RAGEvaluator",
    "EvaluationConfig",
    "EvaluationResult",
    "EvaluationMetrics",
    "EvaluationDataset",
    "create_evaluation_dataset",
    "run_evaluation",
]
