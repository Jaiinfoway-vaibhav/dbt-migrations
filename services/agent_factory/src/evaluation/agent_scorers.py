"""Custom scorers for agent evaluation."""

import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


def create_tool_usage_scorer():
    """
    Create a custom scorer for evaluating tool usage effectiveness.

    Returns:
        Custom scorer function or None if MLflow GenAI scorers not available
    """
    try:
        from mlflow.genai.scorers import Guidelines

        return Guidelines(
            name="tool_usage",
            guidelines="The agent should use tools appropriately when needed. "
                      "Tool calls should be relevant and contribute to answering the question.",
        )
    except ImportError:
        logger.warning("MLflow GenAI scorers not available")
        return None


def create_memory_scorer():
    """
    Create a custom scorer for evaluating memory/context usage.

    Returns:
        Custom scorer function or None if MLflow GenAI scorers not available
    """
    try:
        from mlflow.genai.scorers import Guidelines

        return Guidelines(
            name="memory_usage",
            guidelines="The agent should maintain context across the conversation. "
                      "Responses should be consistent with previous interactions.",
        )
    except ImportError:
        logger.warning("MLflow GenAI scorers not available")
        return None


def create_agent_specific_scorer(name: str, guidelines: str):
    """
    Create a custom scorer with specific guidelines.

    Args:
        name: Scorer name
        guidelines: Evaluation guidelines

    Returns:
        Custom scorer function or None if MLflow GenAI scorers not available
    """
    try:
        from mlflow.genai.scorers import Guidelines

        return Guidelines(name=name, guidelines=guidelines)
    except ImportError:
        logger.warning("MLflow GenAI scorers not available")
        return None
