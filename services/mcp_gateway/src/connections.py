"""
MCP Connections Manager - User-isolated connection management.

This module handles:
- User MCP connections (linked to Nango OAuth)
- Custom MCP servers registration
- Connection status tracking
- User isolation enforcement
"""

import logging
import os
from datetime import datetime
from typing import Any
from uuid import UUID

import asyncpg

logger = logging.getLogger(__name__)

# Database connection
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/intellibooks")


async def get_db_pool():
    """Get database connection pool."""
    return await asyncpg.create_pool(DATABASE_URL, min_size=1, max_size=10)


class MCPConnectionManager:
    """Manages user MCP connections with isolation."""
    
    def __init__(self):
        self._pool = None
    
    async def _get_pool(self):
        if self._pool is None:
            self._pool = await get_db_pool()
        return self._pool
    
    # ==================== USER CONNECTIONS ====================
    
    async def get_user_connections(self, user_id: str, workspace_id: str | None = None) -> list[dict]:
        """Get all MCP connections for a user."""
        pool = await self._get_pool()
        
        query = """
            SELECT id, server_name, provider_key, nango_connection_id, status,
                   enabled_tools, settings, last_used_at, created_at
            FROM mcp_user_connections
            WHERE user_id = $1
        """
        params = [user_id]
        
        if workspace_id:
            query += " AND (workspace_id = $2 OR workspace_id IS NULL)"
            params.append(workspace_id)
        
        query += " ORDER BY server_name"
        
        async with pool.acquire() as conn:
            rows = await conn.fetch(query, *params)
            return [dict(row) for row in rows]
    
    async def get_connection(
        self, user_id: str, server_name: str, workspace_id: str | None = None
    ) -> dict | None:
        """Get a specific connection for a user and server."""
        pool = await self._get_pool()
        
        query = """
            SELECT id, server_name, provider_key, nango_connection_id, status,
                   enabled_tools, settings, last_used_at, created_at
            FROM mcp_user_connections
            WHERE user_id = $1 AND server_name = $2
        """
        params = [user_id, server_name]
        
        if workspace_id:
            query += " AND (workspace_id = $3 OR workspace_id IS NULL)"
            params.append(workspace_id)
        else:
            query += " AND workspace_id IS NULL"
        
        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, *params)
            return dict(row) if row else None
    
    async def get_connection_by_id(self, connection_id: str, user_id: str) -> dict | None:
        """
        Get a connection by ID with user ownership validation.
        
        SECURITY: Always validates user_id to prevent unauthorized access.
        """
        pool = await self._get_pool()
        
        query = """
            SELECT id, user_id, server_name, provider_key, nango_connection_id, status,
                   enabled_tools, settings, last_used_at, created_at
            FROM mcp_user_connections
            WHERE id = $1 AND user_id = $2
        """
        
        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, connection_id, user_id)
            if not row:
                logger.warning(f"🔒 [Security] Connection {connection_id} not found or not owned by user {user_id}")
                return None
            return dict(row)
    
    async def create_connection(
        self,
        user_id: str,
        server_name: str,
        provider_key: str,
        nango_connection_id: str,
        workspace_id: str | None = None,
        enabled_tools: list[str] | None = None,
        settings: dict | None = None,
    ) -> dict:
        """Create a new MCP connection for a user."""
        pool = await self._get_pool()
        
        query = """
            INSERT INTO mcp_user_connections 
                (user_id, server_name, provider_key, nango_connection_id, workspace_id, 
                 enabled_tools, settings, status)
            VALUES ($1, $2, $3, $4, $5, $6, $7, 'connected')
            ON CONFLICT (user_id, server_name, workspace_id)
            DO UPDATE SET 
                nango_connection_id = $4,
                enabled_tools = $6,
                settings = $7,
                status = 'connected',
                updated_at = NOW()
            RETURNING id, server_name, provider_key, nango_connection_id, status, created_at
        """
        
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                query,
                user_id,
                server_name,
                provider_key,
                nango_connection_id,
                workspace_id,
                enabled_tools,
                settings or {},
            )
            logger.info(f"✅ Created/updated connection for user {user_id}, server {server_name}")
            return dict(row)
    
    async def update_connection_status(
        self, user_id: str, server_name: str, status: str, error: str | None = None
    ) -> bool:
        """Update connection status."""
        pool = await self._get_pool()
        
        query = """
            UPDATE mcp_user_connections
            SET status = $3, last_error = $4, updated_at = NOW()
            WHERE user_id = $1 AND server_name = $2
        """
        
        async with pool.acquire() as conn:
            result = await conn.execute(query, user_id, server_name, status, error)
            return result == "UPDATE 1"
    
    async def record_usage(self, user_id: str, server_name: str) -> None:
        """Record that a connection was used."""
        pool = await self._get_pool()
        
        query = """
            UPDATE mcp_user_connections
            SET last_used_at = NOW()
            WHERE user_id = $1 AND server_name = $2
        """
        
        async with pool.acquire() as conn:
            await conn.execute(query, user_id, server_name)
    
    async def delete_connection(self, user_id: str, server_name: str) -> bool:
        """Delete a connection."""
        pool = await self._get_pool()
        
        query = """
            DELETE FROM mcp_user_connections
            WHERE user_id = $1 AND server_name = $2
        """
        
        async with pool.acquire() as conn:
            result = await conn.execute(query, user_id, server_name)
            if result == "DELETE 1":
                logger.info(f"🗑️ Deleted connection for user {user_id}, server {server_name}")
                return True
            return False
    
    async def update_enabled_tools(
        self, user_id: str, server_name: str, enabled_tools: list[str]
    ) -> bool:
        """Update the list of enabled tools for a connection."""
        pool = await self._get_pool()
        
        query = """
            UPDATE mcp_user_connections
            SET enabled_tools = $3, updated_at = NOW()
            WHERE user_id = $1 AND server_name = $2
        """
        
        async with pool.acquire() as conn:
            result = await conn.execute(query, user_id, server_name, enabled_tools)
            return result == "UPDATE 1"
    
    # ==================== CUSTOM SERVERS ====================
    
    async def get_custom_servers(self, user_id: str, workspace_id: str | None = None) -> list[dict]:
        """Get custom MCP servers for a user."""
        pool = await self._get_pool()
        
        query = """
            SELECT id, name, display_name, description, transport, endpoint, 
                   auth_type, tools, is_active, health_status, created_at
            FROM mcp_custom_servers
            WHERE owner_id = $1 AND is_active = true
        """
        params = [user_id]
        
        if workspace_id:
            query += " AND (workspace_id = $2 OR workspace_id IS NULL)"
            params.append(workspace_id)
        
        query += " ORDER BY display_name"
        
        async with pool.acquire() as conn:
            rows = await conn.fetch(query, *params)
            return [dict(row) for row in rows]
    
    async def create_custom_server(
        self,
        owner_id: str,
        name: str,
        display_name: str,
        transport: str,
        endpoint: str | None = None,
        command: str | None = None,
        description: str | None = None,
        auth_type: str = "none",
        tools: list[dict] | None = None,
        workspace_id: str | None = None,
    ) -> dict:
        """Create a custom MCP server."""
        pool = await self._get_pool()
        
        # Validate transport and connection info
        if transport == "http" and not endpoint:
            raise ValueError("endpoint is required for HTTP transport")
        if transport == "stdio" and not command:
            raise ValueError("command is required for stdio transport")
        
        import json
        
        query = """
            INSERT INTO mcp_custom_servers 
                (owner_id, name, display_name, description, transport, endpoint, 
                 command, auth_type, tools, workspace_id)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
            RETURNING id, name, display_name, transport, endpoint, created_at
        """
        
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                query,
                owner_id,
                name,
                display_name,
                description,
                transport,
                endpoint,
                command,
                auth_type,
                json.dumps(tools or []),
                workspace_id,
            )
            logger.info(f"✅ Created custom server '{name}' for user {owner_id}")
            return dict(row)
    
    async def delete_custom_server(self, owner_id: str, server_id: str) -> bool:
        """Delete a custom MCP server (soft delete)."""
        pool = await self._get_pool()
        
        query = """
            UPDATE mcp_custom_servers
            SET is_active = false, updated_at = NOW()
            WHERE id = $1 AND owner_id = $2
        """
        
        async with pool.acquire() as conn:
            result = await conn.execute(query, server_id, owner_id)
            return result == "UPDATE 1"


# Global connection manager instance
connection_manager = MCPConnectionManager()

