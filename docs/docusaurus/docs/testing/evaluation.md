---
sidebar_position: 5
---

# RAG Evaluation

Guide to evaluating RAG (Retrieval-Augmented Generation) quality in Intellibooks Studio.

## Overview

RAG evaluation measures the quality of:
- **Retrieval**: Finding relevant document chunks
- **Generation**: Producing accurate, grounded answers
- **End-to-end**: Overall system performance

**Location:** `services/rag/src/evaluation/`

## Evaluation Metrics

### Retrieval Metrics

| Metric | Description | Target |
|--------|-------------|--------|
| Precision@K | Relevant docs in top K results | > 0.8 |
| Recall@K | Coverage of all relevant docs | > 0.7 |
| MRR | Mean Reciprocal Rank | > 0.85 |
| NDCG | Normalized Discounted Cumulative Gain | > 0.8 |

### Generation Metrics

| Metric | Description | Target |
|--------|-------------|--------|
| Faithfulness | Answer grounded in sources | > 0.9 |
| Relevance | Answer addresses the question | > 0.85 |
| Coherence | Logical and well-structured | > 0.8 |
| Fluency | Natural language quality | > 0.9 |

### Latency Metrics

| Metric | Description | Target |
|--------|-------------|--------|
| Retrieval P95 | 95th percentile retrieval time | < 200ms |
| Generation P95 | 95th percentile generation time | < 2s |
| E2E P95 | End-to-end response time | < 3s |

## Running Evaluations

### Quick Evaluation

```bash
# Run evaluation suite
cd services/rag
python -m src.evaluation.evaluator

# Run specific evaluation
python -m src.evaluation.evaluator --type retrieval

# Run with custom dataset
python -m src.evaluation.evaluator --dataset path/to/eval_data.json
```

### Evaluation Script

```python
# services/rag/src/evaluation/evaluator.py
from dataclasses import dataclass
from typing import List
import asyncio

@dataclass
class EvalResult:
    query: str
    expected: str
    actual: str
    retrieval_score: float
    generation_score: float
    latency_ms: float

class RAGEvaluator:
    def __init__(self, rag_service):
        self.rag = rag_service

    async def evaluate_retrieval(
        self,
        query: str,
        expected_docs: List[str]
    ) -> dict:
        """Evaluate retrieval quality."""
        results = await self.rag.search(query, top_k=10)

        retrieved_ids = [r.document_id for r in results]

        # Calculate metrics
        relevant_in_results = len(set(retrieved_ids) & set(expected_docs))
        precision = relevant_in_results / len(retrieved_ids)
        recall = relevant_in_results / len(expected_docs)

        # MRR
        mrr = 0
        for i, doc_id in enumerate(retrieved_ids):
            if doc_id in expected_docs:
                mrr = 1 / (i + 1)
                break

        return {
            "precision": precision,
            "recall": recall,
            "mrr": mrr,
        }

    async def evaluate_generation(
        self,
        query: str,
        expected_answer: str,
        context: List[str]
    ) -> dict:
        """Evaluate generation quality."""
        response = await self.rag.query(query)

        # Use LLM to score faithfulness and relevance
        faithfulness = await self._score_faithfulness(
            response.answer,
            context
        )
        relevance = await self._score_relevance(
            query,
            response.answer
        )

        return {
            "faithfulness": faithfulness,
            "relevance": relevance,
            "answer": response.answer,
        }

    async def run_evaluation(self, dataset: List[dict]) -> dict:
        """Run full evaluation on dataset."""
        results = []

        for item in dataset:
            retrieval = await self.evaluate_retrieval(
                item["query"],
                item["relevant_docs"]
            )
            generation = await self.evaluate_generation(
                item["query"],
                item["expected_answer"],
                item["context"]
            )

            results.append({
                "query": item["query"],
                "retrieval": retrieval,
                "generation": generation,
            })

        # Aggregate metrics
        return self._aggregate_results(results)
```

## Evaluation Dataset

Create evaluation datasets:

```json
// data/eval_dataset.json
{
  "dataset_name": "intellibooks_eval_v1",
  "version": "1.0.0",
  "items": [
    {
      "id": "eval_001",
      "query": "What is machine learning?",
      "relevant_docs": ["doc_ml_intro", "doc_ml_basics"],
      "expected_answer": "Machine learning is a subset of AI...",
      "context": [
        "Machine learning is a subset of artificial intelligence...",
        "ML algorithms learn from data..."
      ],
      "difficulty": "easy"
    },
    {
      "id": "eval_002",
      "query": "How does gradient descent work?",
      "relevant_docs": ["doc_optimization", "doc_ml_training"],
      "expected_answer": "Gradient descent is an optimization algorithm...",
      "context": [
        "Gradient descent minimizes the loss function...",
        "The learning rate controls step size..."
      ],
      "difficulty": "medium"
    }
  ]
}
```

## Faithfulness Scoring

Using LLM-as-judge for faithfulness:

```python
async def _score_faithfulness(
    self,
    answer: str,
    context: List[str]
) -> float:
    """Score if answer is grounded in context."""
    prompt = f"""
    Context:
    {chr(10).join(context)}

    Answer:
    {answer}

    Score the faithfulness of the answer to the context.
    Only consider if the answer is supported by the context.
    Score from 0.0 to 1.0.

    Respond with just the score.
    """

    response = await self.llm.generate(prompt)
    return float(response.strip())
```

## Automated Evaluation Pipeline

### Daily Evaluation

```python
# scripts/daily_eval.py
import asyncio
from datetime import datetime
from services.rag.src.evaluation.evaluator import RAGEvaluator

async def run_daily_evaluation():
    evaluator = RAGEvaluator()

    # Load dataset
    with open("data/eval_dataset.json") as f:
        dataset = json.load(f)["items"]

    # Run evaluation
    results = await evaluator.run_evaluation(dataset)

    # Save results
    output = {
        "timestamp": datetime.utcnow().isoformat(),
        "results": results,
    }

    with open(f"eval_results/{datetime.now().date()}.json", "w") as f:
        json.dump(output, f, indent=2)

    # Alert if metrics drop
    if results["faithfulness"] < 0.9:
        send_alert("Faithfulness dropped below threshold")

if __name__ == "__main__":
    asyncio.run(run_daily_evaluation())
```

### Airflow DAG

```python
# infrastructure/airflow/dags/eval_dag.py
from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime, timedelta

default_args = {
    "owner": "intellibooks",
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    "rag_evaluation",
    default_args=default_args,
    description="Daily RAG evaluation",
    schedule_interval="0 2 * * *",  # 2 AM daily
    start_date=datetime(2025, 1, 1),
    catchup=False,
) as dag:

    evaluate_retrieval = PythonOperator(
        task_id="evaluate_retrieval",
        python_callable=run_retrieval_eval,
    )

    evaluate_generation = PythonOperator(
        task_id="evaluate_generation",
        python_callable=run_generation_eval,
    )

    generate_report = PythonOperator(
        task_id="generate_report",
        python_callable=generate_eval_report,
    )

    [evaluate_retrieval, evaluate_generation] >> generate_report
```

## Viewing Results

### CLI Report

```bash
python -m src.evaluation.report --date 2025-12-30
```

Output:
```
=== RAG Evaluation Report ===
Date: 2025-12-30
Dataset: intellibooks_eval_v1 (100 items)

Retrieval Metrics:
  Precision@5:  0.85
  Recall@10:    0.78
  MRR:          0.89
  NDCG:         0.82

Generation Metrics:
  Faithfulness: 0.92
  Relevance:    0.88
  Coherence:    0.85

Latency (P95):
  Retrieval:    145ms
  Generation:   1.8s
  End-to-end:   2.1s

Status: PASS (all metrics within threshold)
```

### Grafana Dashboard

Metrics are exported to Prometheus and visualized in Grafana:

- `rag_retrieval_precision`
- `rag_retrieval_recall`
- `rag_generation_faithfulness`
- `rag_latency_p95`

## A/B Testing RAG Changes

Use the A/B testing framework to compare RAG configurations:

```python
from packages.ab_testing import ABTestingClient

ab_client = ABTestingClient([
    {
        "id": "rag-reranker-v2",
        "name": "New Reranker",
        "variants": [
            {"id": "control", "name": "Current Reranker"},
            {"id": "treatment", "name": "Cohere Reranker v2"},
        ],
        "allocation": [50, 50],
        "status": "running",
    }
])

# In RAG service
variant = ab_client.get_variant("rag-reranker-v2", {"userId": user_id})
if variant == "treatment":
    use_new_reranker()
else:
    use_current_reranker()
```

## Best Practices

1. **Golden dataset** - Maintain a curated evaluation set
2. **Version datasets** - Track changes to evaluation data
3. **Regular evaluation** - Run daily/weekly evaluations
4. **Threshold alerts** - Alert when metrics drop
5. **A/B testing** - Test changes before deployment
6. **Human evaluation** - Periodic human review for quality
7. **Error analysis** - Review failed cases for insights
