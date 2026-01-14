"""Background worker for agent evaluation using MLflow GenAI.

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
from uuid import uuid4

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


class AgentEvaluationWorker:
    """Worker for running agent evaluations in background."""

    def __init__(self):
        self.agent_factory = None
        self.evaluator = None

    async def initialize(self):
        """Initialize agent factory and evaluator."""
        try:
            from agent_factory.src.factory import DeepAgentFactory
            from agent_factory.src.evaluation.agent_evaluator import AgentEvaluator

            self.agent_factory = DeepAgentFactory()
            self.evaluator = AgentEvaluator(agent_factory=self.agent_factory)

            logger.info("Agent evaluation worker initialized")
        except Exception as e:
            logger.error(f"Failed to initialize agent evaluation worker: {e}")
            raise

    async def run_evaluation(
        self,
        agent_id: str,
        agent_config: Dict[str, Any],
        dataset: List[Dict[str, Any]],
        user_id: str = "evaluation_user",
        scorers: Optional[List] = None,
    ) -> Dict[str, Any]:
        """
        Run evaluation on an agent.

        Args:
            agent_id: Agent ID
            agent_config: Agent configuration dictionary
            dataset: MLflow GenAI dataset format
            user_id: User ID for agent creation
            scorers: Optional list of MLflow scorers

        Returns:
            Evaluation results dictionary
        """
        if not self.evaluator:
            await self.initialize()

        try:
            logger.info(f"Running agent evaluation for {agent_id} on {len(dataset)} items")
            results = self.evaluator.evaluate_with_mlflow_genai(
                agent_id=agent_id,
                agent_config=agent_config,
                dataset=dataset,
                user_id=user_id,
                scorers=scorers,
            )

            return {
                "success": True,
                "method": "mlflow_genai",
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
            - agent_id: Agent ID
            - agent_config: Agent configuration
            - dataset: Evaluation dataset
            - user_id: User ID
            - scorers: Optional scorers

    Returns:
        Job results
    """
    worker = AgentEvaluationWorker()
    await worker.initialize()

    agent_id = job_data.get("agent_id")
    agent_config = job_data.get("agent_config", {})
    dataset = job_data.get("dataset", [])
    user_id = job_data.get("user_id", "evaluation_user")
    scorers = job_data.get("scorers")

    results = await worker.run_evaluation(
        agent_id=agent_id,
        agent_config=agent_config,
        dataset=dataset,
        user_id=user_id,
        scorers=scorers,
    )

    return results


def main():
    """Main entry point for worker subprocess."""
    import argparse

    parser = argparse.ArgumentParser(description="Agent Evaluation Worker")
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
