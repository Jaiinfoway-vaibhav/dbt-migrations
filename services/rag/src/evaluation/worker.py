"""Background worker for RAG evaluation using MLflow GenAI.

This worker runs evaluations in a separate process/subprocess,
similar to Node.js workers. It's triggered by API endpoints
and runs evaluations asynchronously without blocking user requests.
"""

import sys
import json
import logging
import asyncio
from pathlib import Path
from typing import Dict, Any, Optional, List

# Add services to path for imports
project_root = Path(__file__).parent.parent.parent.parent.parent
services_path = project_root / "services"
if str(services_path) not in sys.path:
    sys.path.insert(0, str(services_path))

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class RAGEvaluationWorker:
    """Worker for running RAG evaluations in background."""

    def __init__(self):
        self.pipeline = None
        self.evaluator = None

    async def initialize(self):
        """Initialize RAG pipeline and evaluator."""
        try:
            from rag.src.rag_pipeline import IntelliBooksPipeline, load_config
            from rag.src.evaluation.evaluator import RAGEvaluator

            config = load_config()
            self.pipeline = IntelliBooksPipeline(config)
            self.evaluator = RAGEvaluator(rag_pipeline=self.pipeline)

            logger.info("RAG evaluation worker initialized")
        except Exception as e:
            logger.error(f"Failed to initialize RAG evaluation worker: {e}")
            raise

    async def run_evaluation(
        self,
        dataset: List[Dict[str, Any]],
        top_k: int = 5,
        use_mlflow_genai: bool = True,
        scorers: Optional[List] = None,
    ) -> Dict[str, Any]:
        """
        Run evaluation on a dataset.

        Args:
            dataset: MLflow GenAI dataset format or EvaluationDataset
            top_k: Number of documents to retrieve
            use_mlflow_genai: If True, use mlflow.genai.evaluate()
            scorers: Optional list of MLflow scorers

        Returns:
            Evaluation results dictionary
        """
        if not self.evaluator:
            await self.initialize()

        try:
            if use_mlflow_genai:
                # Use MLflow GenAI evaluation
                logger.info(f"Running MLflow GenAI evaluation on {len(dataset)} items")
                results = self.evaluator.evaluate_with_mlflow_genai(
                    dataset=dataset,
                    top_k=top_k,
                    scorers=scorers,
                )
                return {
                    "success": True,
                    "method": "mlflow_genai",
                    "results": results,
                }
            else:
                # Use traditional evaluation
                from rag.src.evaluation.evaluator import EvaluationDataset

                # Convert dataset format if needed
                if isinstance(dataset, list) and dataset and isinstance(dataset[0], dict):
                    if "inputs" in dataset[0]:
                        # MLflow format - convert to EvaluationDataset
                        queries = [item["inputs"].get("question", "") for item in dataset]
                        expected_answers = [
                            item.get("expectations", {}).get("expected_response")
                            for item in dataset
                        ]
                        eval_dataset = EvaluationDataset(
                            name="worker_eval",
                            queries=queries,
                            expected_answers=expected_answers,
                        )
                    else:
                        # Already in EvaluationDataset format
                        eval_dataset = dataset
                else:
                    eval_dataset = dataset

                logger.info(f"Running traditional evaluation on {len(eval_dataset.queries)} queries")
                results = await self.evaluator.evaluate_dataset(eval_dataset, top_k=top_k)
                return {
                    "success": True,
                    "method": "traditional",
                    "results": results,
                }

        except Exception as e:
            logger.error(f"Evaluation failed: {e}")
            return {
                "success": False,
                "error": str(e),
            }


async def run_worker_job(job_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Run a single evaluation job.

    Args:
        job_data: Job data containing:
            - dataset: Evaluation dataset
            - top_k: Number of documents to retrieve
            - use_mlflow_genai: Whether to use MLflow GenAI evaluation
            - scorers: Optional scorers

    Returns:
        Job results
    """
    worker = RAGEvaluationWorker()
    await worker.initialize()

    dataset = job_data.get("dataset", [])
    top_k = job_data.get("top_k", 5)
    use_mlflow_genai = job_data.get("use_mlflow_genai", True)
    scorers = job_data.get("scorers")

    results = await worker.run_evaluation(
        dataset=dataset,
        top_k=top_k,
        use_mlflow_genai=use_mlflow_genai,
        scorers=scorers,
    )

    return results


def main():
    """Main entry point for worker subprocess."""
    import argparse

    parser = argparse.ArgumentParser(description="RAG Evaluation Worker")
    parser.add_argument("--job-file", type=str, help="Path to job JSON file")
    parser.add_argument("--job-data", type=str, help="Job data as JSON string")
    parser.add_argument("--output-file", type=str, help="Path to output results JSON file")

    args = parser.parse_args()

    # Load job data
    if args.job_file:
        with open(args.job_file, "r") as f:
            job_data = json.load(f)
    elif args.job_data:
        job_data = json.loads(args.job_data)
    else:
        logger.error("Either --job-file or --job-data must be provided")
        sys.exit(1)

    # Run evaluation
    try:
        results = asyncio.run(run_worker_job(job_data))

        # Save results
        if args.output_file:
            with open(args.output_file, "w") as f:
                json.dump(results, f, indent=2, default=str)
            logger.info(f"Results saved to: {args.output_file}")
        else:
            # Print results to stdout
            print(json.dumps(results, indent=2, default=str))

        sys.exit(0 if results.get("success") else 1)

    except Exception as e:
        logger.error(f"Worker job failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
