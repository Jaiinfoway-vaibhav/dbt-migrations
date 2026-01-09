"""Sub-agent configuration management."""

import json
import logging
from typing import Any, Dict, List

from .database import execute_sql, fetch_all

logger = logging.getLogger(__name__)


class SubAgentManager:
    """Manages sub-agents configuration for dynamic agents."""

    def create_subagent_config(
        self,
        name: str,
        description: str,
        system_prompt: str,
        tools: List[str],
    ) -> Dict[str, Any]:
        """
        Creates sub-agent configuration dict.

        Returns:
        {
            "name": "deep-researcher",
            "description": "Specialized agent for deep research",
            "system_prompt": "You are a specialized...",
            "tools": ["knowledge_search", "query_knowledge_base"]
        }
        """
        return {
            "name": name,
            "description": description,
            "system_prompt": system_prompt,
            "tools": tools,
        }

    async def store_subagents(
        self,
        agent_id: str,
        subagents: List[Dict[str, Any]],
    ) -> None:
        """
        Stores sub-agents in database.

        Each sub-agent stored as JSONB in agent_subagents table.
        """
        for index, subagent in enumerate(subagents):
            await execute_sql(
                """
                INSERT INTO agent_subagents (agent_id, subagent_index, subagent_config)
                VALUES ($1, $2, $3::jsonb)
                ON CONFLICT (agent_id, subagent_index)
                DO UPDATE SET subagent_config = $3::jsonb
                """,
                agent_id,
                index,
                json.dumps(subagent),
            )

        logger.info(f"Stored {len(subagents)} sub-agents for agent {agent_id}")

    async def load_subagents(
        self,
        agent_id: str,
    ) -> List[Dict[str, Any]]:
        """
        Loads sub-agents from database.

        Returns list of sub-agent configs ready for create_deep_agent().
        """
        rows = await fetch_all(
            """
            SELECT subagent_config
            FROM agent_subagents
            WHERE agent_id = $1
            ORDER BY subagent_index
            """,
            agent_id
        )

        return [json.loads(row["subagent_config"]) for row in rows]

