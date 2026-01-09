"""Agent-Connection mapping manager for MCP OAuth isolation."""

import logging
from typing import Dict, List, Optional

from .database import execute_sql, fetch_one, fetch_all

logger = logging.getLogger(__name__)


class AgentConnectionManager:
    """Manages mappings between agents and Nango OAuth connections."""

    async def map_agent_connection(
        self,
        agent_id: str,
        user_id: str,
        mcp_server_name: str,
        nango_provider_key: str,
        nango_connection_id: str,
    ) -> bool:
        """
        Map an agent to a specific Nango connection for an MCP server.
        
        Args:
            agent_id: The agent ID
            user_id: The user who owns this mapping
            mcp_server_name: MCP server name (e.g., 'gmail-mcp')
            nango_provider_key: Nango provider key (e.g., 'google-mail')
            nango_connection_id: The specific Nango connection ID to use
            
        Returns:
            True if successful
        """
        try:
            await execute_sql(
                """
                INSERT INTO agent_connections 
                (agent_id, user_id, mcp_server_name, nango_provider_key, nango_connection_id, is_active)
                VALUES ($1, $2, $3, $4, $5, $6)
                ON CONFLICT (agent_id, user_id, mcp_server_name)
                DO UPDATE SET
                    nango_provider_key = EXCLUDED.nango_provider_key,
                    nango_connection_id = EXCLUDED.nango_connection_id,
                    is_active = EXCLUDED.is_active,
                    updated_at = CURRENT_TIMESTAMP
                """,
                agent_id,
                user_id,
                mcp_server_name,
                nango_provider_key,
                nango_connection_id,
                True,
            )
            logger.info(
                f"Mapped agent {agent_id} to connection {nango_connection_id} "
                f"for {mcp_server_name} (user: {user_id})"
            )
            return True
        except Exception as e:
            logger.error(f"Failed to map agent connection: {e}")
            return False

    async def get_agent_connection(
        self,
        agent_id: str,
        user_id: str,
        mcp_server_name: str,
    ) -> Optional[Dict[str, str]]:
        """
        Get the Nango connection ID for an agent's MCP server.
        
        Args:
            agent_id: The agent ID
            user_id: The user ID
            mcp_server_name: MCP server name (e.g., 'gmail-mcp')
            
        Returns:
            Dict with 'connection_id' and 'provider_key', or None if not mapped
        """
        try:
            row = await fetch_one(
                """
                SELECT nango_connection_id, nango_provider_key, is_active
                FROM agent_connections
                WHERE agent_id = $1 AND user_id = $2 AND mcp_server_name = $3
                """,
                agent_id,
                user_id,
                mcp_server_name,
            )
            
            if row and row.get("is_active"):
                return {
                    "connection_id": row["nango_connection_id"],
                    "provider_key": row["nango_provider_key"],
                }
            return None
        except Exception as e:
            logger.error(f"Failed to get agent connection: {e}")
            return None

    async def list_agent_connections(
        self,
        agent_id: str,
        user_id: str,
    ) -> List[Dict[str, str]]:
        """
        List all connection mappings for an agent.
        
        Args:
            agent_id: The agent ID
            user_id: The user ID
            
        Returns:
            List of connection mappings
        """
        try:
            rows = await fetch_all(
                """
                SELECT mcp_server_name, nango_provider_key, nango_connection_id, is_active
                FROM agent_connections
                WHERE agent_id = $1 AND user_id = $2
                ORDER BY mcp_server_name
                """,
                agent_id,
                user_id,
            )
            
            return [
                {
                    "mcp_server_name": row["mcp_server_name"],
                    "provider_key": row["nango_provider_key"],
                    "connection_id": row["nango_connection_id"],
                    "is_active": row["is_active"],
                }
                for row in rows
            ]
        except Exception as e:
            logger.error(f"Failed to list agent connections: {e}")
            return []

    async def remove_agent_connection(
        self,
        agent_id: str,
        user_id: str,
        mcp_server_name: str,
    ) -> bool:
        """
        Remove a connection mapping for an agent.
        
        Args:
            agent_id: The agent ID
            user_id: The user ID
            mcp_server_name: MCP server name
            
        Returns:
            True if successful
        """
        try:
            await execute_sql(
                """
                DELETE FROM agent_connections
                WHERE agent_id = $1 AND user_id = $2 AND mcp_server_name = $3
                """,
                agent_id,
                user_id,
                mcp_server_name,
            )
            logger.info(
                f"Removed connection mapping for agent {agent_id}, "
                f"server {mcp_server_name} (user: {user_id})"
            )
            return True
        except Exception as e:
            logger.error(f"Failed to remove agent connection: {e}")
            return False

