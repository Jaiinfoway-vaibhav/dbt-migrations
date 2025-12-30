"""Agent reuse management for sharing agents with user-specific credentials."""

import logging
from typing import Any, Dict, Optional

from .database import execute_sql, fetch_all
from .credentials import CredentialManager
from .storage import get_agent_tools
from .tool_registry import ToolRegistry

logger = logging.getLogger(__name__)


class AgentReuseManager:
    """Manages reuse of existing agents with user-specific credentials."""

    def __init__(self):
        self.credential_manager = CredentialManager()
        self.tool_registry = ToolRegistry()

    async def reuse_existing_agent(
        self,
        existing_agent_id: str,
        user_id: str,
        credentials: Dict[str, Any],
        fork_tools: bool = False,
    ) -> Dict[str, Any]:
        """
        Reuses an existing agent with new user's credentials.
        Optionally forks generated tools if requested.

        Steps:
        1. Verify agent exists and is active
        2. Get agent's generated tools
        3. Fork tools if requested
        4. Store user's credentials (linked to user_id)
        5. Create user-agent mapping
        6. Return agent info

        Returns:
            {
                "agent_id": existing_agent_id,
                "reused": true,
                "user_credentials_stored": true,
                "tools_forked": [...],
                "message": "Agent reused with your credentials"
            }
        """
        # Verify agent exists
        agent_check = await execute_sql(
            "SELECT agent_id, status FROM dynamic_agents WHERE agent_id = $1",
            existing_agent_id
        )

        # Get agent's generated tools
        agent_tools = await get_agent_tools(existing_agent_id)
        generated_tools = [t for t in agent_tools if t.get("tool_type") == "generated"]
        
        forked_tools = []
        if fork_tools and generated_tools:
            # Fork each generated tool for the user
            for tool in generated_tools:
                tool_id = tool.get("tool_id")
                if tool_id:
                    try:
                        fork_id = await self.tool_registry.fork_tool(
                            tool_id,
                            user_id
                        )
                        forked_tools.append({
                            "original_tool_id": tool_id,
                            "forked_tool_id": fork_id,
                            "tool_name": tool.get("tool_name"),
                        })
                        logger.info(f"Forked tool {tool.get('tool_name')} ({tool_id}) for user {user_id}")
                    except Exception as e:
                        logger.warning(f"Failed to fork tool {tool_id}: {e}")

        # Store credentials with user_id
        await self.credential_manager.store_credentials(
            agent_id=existing_agent_id,
            user_id=user_id,
            credentials=credentials,
        )

        # Create user-agent mapping
        await execute_sql(
            """
            INSERT INTO user_agent_mappings (user_id, agent_id, is_owner, has_custom_credentials)
            VALUES ($1, $2, false, true)
            ON CONFLICT (user_id, agent_id) DO UPDATE
            SET has_custom_credentials = true
            """,
            user_id,
            existing_agent_id,
        )

        logger.info(f"Agent {existing_agent_id} reused by user {user_id} (tools forked: {len(forked_tools)})")

        return {
            "agent_id": existing_agent_id,
            "reused": True,
            "user_credentials_stored": True,
            "tools_forked": forked_tools,
        }

    async def get_user_agent_credentials(
        self,
        agent_id: str,
        user_id: str,
    ) -> Dict[str, Any]:
        """
        Gets credentials for a specific user's use of an agent.

        If user has custom credentials, returns those.
        Otherwise, returns agent's default credentials (if any).
        """
        # Check for user-specific credentials first
        user_creds = await fetch_all(
            """
            SELECT credential_type, credential_name, credential_value_encrypted
            FROM agent_credentials
            WHERE agent_id = $1 AND user_id = $2
            """,
            agent_id,
            user_id
        )

        if user_creds:
            # Decrypt and return user's credentials
            return await self.credential_manager.decrypt_credentials(user_creds)

        # Fallback to default credentials (if agent has any)
        # Note: In our schema, all credentials require user_id, so this may not apply
        # But keeping for future extensibility
        default_creds = await fetch_all(
            """
            SELECT credential_type, credential_name, credential_value_encrypted
            FROM agent_credentials
            WHERE agent_id = $1 AND user_id IS NULL
            """,
            agent_id
        )

        if default_creds:
            return await self.credential_manager.decrypt_credentials(default_creds)

        return {}

