"""Dynamic Deep Agent wrapper that combines Deep Agents with BaseAgent framework."""

import logging
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class DynamicDeepAgent:
    """
    Wrapper that combines Deep Agents with BaseAgent framework.
    Provides unified interface for dynamically created agents.
    """

    def __init__(
        self,
        agent_id: str,
        deep_agent_instance: Any,  # The actual Deep Agent
        agent_config: Dict[str, Any],
    ):
        self.agent_id = agent_id
        self.deep_agent = deep_agent_instance
        self.config = agent_config
        self.logger = logging.getLogger(f"DynamicAgent.{agent_id}")

    async def execute(
        self,
        task: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Execute a task with the agent.

        Args:
            task: The task to execute
            context: Optional context information

        Returns:
            {
                "success": bool,
                "result": Any,
                "error": Optional[str],
                "tools_used": List[str],
            }
        """
        try:
            # Build input for Deep Agent
            input_data = task
            if context:
                input_data = f"{task}\n\nContext: {context}"

            # Execute via Deep Agent
            result = await self.deep_agent.ainvoke(input_data)

            return {
                "success": True,
                "result": result,
                "error": None,
                "tools_used": [],  # TODO: Extract from Deep Agent response
            }
        except Exception as e:
            self.logger.error(f"Agent execution failed: {e}")
            return {
                "success": False,
                "result": None,
                "error": str(e),
                "tools_used": [],
            }

    def get_info(self) -> Dict[str, Any]:
        """Get agent information."""
        return {
            "agent_id": self.agent_id,
            "name": self.config.get("name"),
            "description": self.config.get("description"),
            "status": "active",
        }

