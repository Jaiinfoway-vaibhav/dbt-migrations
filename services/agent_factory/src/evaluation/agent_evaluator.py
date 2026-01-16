"""Agent evaluator using MLflow GenAI evaluation."""

import logging
import asyncio
from typing import Dict, Any, Optional, List

logger = logging.getLogger(__name__)


class AgentEvaluator:
    """Evaluator for agents using MLflow GenAI evaluation."""

    def __init__(self, agent_factory=None):
        """
        Initialize agent evaluator.

        Args:
            agent_factory: DeepAgentFactory instance for creating agents
        """
        self.agent_factory = agent_factory

    def evaluate_with_mlflow_genai(
        self,
        agent_id: str,
        agent_config: Dict[str, Any],
        dataset: List[Dict[str, Any]],
        user_id: str = "evaluation_user",
        scorers: Optional[List] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Evaluate an agent using MLflow GenAI evaluation API.

        This method uses mlflow.genai.evaluate() for systematic evaluation
        with built-in LLM-as-a-Judge scorers. Results are automatically
        logged to MLflow.

        Args:
            agent_id: Agent ID
            agent_config: Agent configuration dictionary
            dataset: MLflow GenAI dataset format: [
                {"inputs": {"question": "..."}, "expectations": {"expected_response": "..."}},
                ...
            ]
            user_id: User ID for agent creation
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

            if not self.agent_factory:
                logger.error("Agent factory not available for evaluation")
                return None

            # Create agent instance (cache it for reuse)
            agent_instance = None

            async def _create_agent():
                """Create agent instance."""
                nonlocal agent_instance
                if agent_instance is None:
                    result = await self.agent_factory.create_agent(agent_config, user_id)
                    agent_instance = result.get("deep_agent")
                return agent_instance

            # Create predict_fn wrapper for agent
            # MLflow GenAI evaluate expects a synchronous function
            async def _async_invoke(question: str) -> str:
                """Async helper to run agent."""
                try:
                    agent = await _create_agent()
                    if not agent:
                        return "Error: Failed to create agent"

                    # Invoke agent with question
                    # The exact method depends on the agent implementation
                    if hasattr(agent, "invoke"):
                        result = await agent.invoke({"input": question})
                    elif hasattr(agent, "run"):
                        result = await agent.run(question)
                    elif hasattr(agent, "execute"):
                        result = await agent.execute(question)
                    else:
                        # Try calling directly
                        result = await agent(question)

                    # Extract response
                    if isinstance(result, dict):
                        return result.get("output", result.get("response", str(result)))
                    elif hasattr(result, "content"):
                        return result.content
                    else:
                        return str(result)

                except Exception as e:
                    logger.error(f"Error in async invoke: {e}")
                    return f"Error: {str(e)}"

            def predict_fn(inputs: Dict[str, Any]) -> str:
                """Predict function for MLflow GenAI evaluation."""
                # Handle both dict and string inputs
                if isinstance(inputs, dict):
                    question = inputs.get("question", inputs.get("input", ""))
                else:
                    question = str(inputs)

                if not question:
                    return ""

                # Run async invoke using asyncio.run() (safe in background workers)
                try:
                    return asyncio.run(_async_invoke(question))
                except Exception as e:
                    logger.error(f"Error in predict_fn: {e}")
                    return f"Error: {str(e)}"

            # Set up default scorers if not provided
            if scorers is None:
                try:
                    from mlflow.genai.scorers import Correctness, Guidelines
                    scorers = [
                        Correctness(),
                        Guidelines(
                            name="relevance",
                            guidelines="The response should be relevant and helpful to the question",
                        ),
                    ]
                except ImportError:
                    logger.warning("MLflow GenAI scorers not available")
                    return None

            # Run MLflow GenAI evaluation
            logger.info(f"Running MLflow GenAI evaluation on agent {agent_id} with {len(dataset)} items")
            results = mlflow.genai.evaluate(
                data=dataset,
                predict_fn=predict_fn,
                scorers=scorers,
            )

            logger.info("MLflow GenAI evaluation completed")
            return {
                "results": results,
                "agent_id": agent_id,
                "dataset_size": len(dataset),
            }

        except Exception as e:
            logger.error(f"Failed to run MLflow GenAI evaluation: {e}")
            return None
