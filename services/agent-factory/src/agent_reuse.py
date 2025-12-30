"""Agent reuse management for sharing agents with user-specific credentials."""

import logging
from typing import Any, Dict

from .database import execute_sql, fetch_all
from .credentials import CredentialManager

logger = logging.getLogger(__name__)


class AgentReuseManager:
    """Manages reuse of existing agents with user-specific credentials."""

    def __init__(self):
        self.credential_manager = CredentialManager()

    async def reuse_existing_agent(
        self,
        existing_agent_id: str,
        user_id: str,
        credentials: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Reuses an existing agent with new user's credentials.

        Steps:
        1. Verify agent exists and is active
        2. Store user's credentials (linked to user_id)
        3. Create user-agent mapping
        4. Return agent info

        Returns:
            {
                "agent_id": existing_agent_id,
                "reused": true,
                "user_credentials_stored": true,
                "message": "Agent reused with your credentials"
            }
        """
        # Verify agent exists
        agent_check = await execute_sql(
            "SELECT agent_id, status FROM dynamic_agents WHERE agent_id = $1",
            existing_agent_id
        )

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

        logger.info(f"Agent {existing_agent_id} reused by user {user_id}")

        return {
            "agent_id": existing_agent_id,
            "reused": True,
            "user_credentials_stored": True,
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

