"""Tool registry for managing generated tools, sharing, and forking."""

import json
import logging
from typing import Any, Dict, List, Optional
from uuid import uuid4

from .database import execute_sql, fetch_all, fetch_one

logger = logging.getLogger(__name__)


class ToolRegistry:
    """Manages tool storage, sharing, and forking."""

    async def register_tool(
        self,
        tool_code: str,
        tool_name: str,
        dependencies: List[str],
        user_id: str,
        is_shared: bool = False,
        description: str = "",
        parent_tool_id: Optional[str] = None,
    ) -> str:
        """
        Registers a new generated tool.
        Returns tool_id.
        """
        # Check if tool with same name exists for this user
        existing = await self._find_tool_by_name(tool_name, user_id)
        
        if existing:
            # Create new version
            version = existing.get("version", 1) + 1
        else:
            version = 1
        
        tool_id = str(uuid4())
        dependencies_json = json.dumps(dependencies) if dependencies else "[]"
        
        await execute_sql(
            """
            INSERT INTO generated_tools 
            (tool_id, tool_name, tool_code, tool_description, dependencies, 
             created_by, is_shared, parent_tool_id, version, status)
            VALUES ($1, $2, $3, $4, $5::jsonb, $6, $7, $8, $9, 'active')
            """,
            tool_id,
            tool_name,
            tool_code,
            description,
            dependencies_json,
            user_id,
            is_shared,
            parent_tool_id,
            version,
        )
        
        logger.info(f"Registered tool {tool_name} (id: {tool_id}) for user {user_id}")
        return tool_id
    
    async def fork_tool(
        self,
        parent_tool_id: str,
        user_id: str,
        modifications: Optional[str] = None,
    ) -> str:
        """
        Forks a tool for a user.
        If modifications provided, applies them to create new version.
        Returns new tool_id.
        """
        # Get parent tool
        parent = await self.get_tool(parent_tool_id, user_id)
        
        if not parent:
            raise ValueError(f"Parent tool {parent_tool_id} not found")
        
        # Check permissions
        if not parent["is_shared"] and parent["created_by"] != user_id:
            raise ValueError("Cannot fork private tool")
        
        # Create fork
        tool_code = modifications if modifications else parent["tool_code"]
        tool_name = parent["tool_name"]
        dependencies = parent.get("dependencies", [])
        if isinstance(dependencies, str):
            dependencies = json.loads(dependencies)
        
        # Check if user already has a fork
        existing_fork = await self._find_user_fork(parent_tool_id, user_id)
        
        if existing_fork:
            # Update existing fork
            await self._update_tool(existing_fork["tool_id"], tool_code)
            logger.info(f"Updated existing fork {existing_fork['tool_id']} for user {user_id}")
            return existing_fork["tool_id"]
        else:
            # Create new fork
            return await self.register_tool(
                tool_code=tool_code,
                tool_name=tool_name,
                dependencies=dependencies,
                user_id=user_id,
                is_shared=False,  # Forks are private by default
                description=f"Forked from {parent['tool_name']}",
                parent_tool_id=parent_tool_id,
            )
    
    async def get_tool(
        self,
        tool_id: str,
        user_id: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Gets a tool by ID if user has access.
        """
        tool = await fetch_one(
            """
            SELECT tool_id, tool_name, tool_code, tool_description, dependencies,
                   created_by, is_shared, is_system_tool, parent_tool_id, version, status
            FROM generated_tools
            WHERE tool_id = $1
            AND status = 'active'
            AND (
                created_by = $2
                OR is_shared = true
                OR is_system_tool = true
            )
            """,
            tool_id,
            user_id,
        )
        
        if tool and tool.get("dependencies"):
            if isinstance(tool["dependencies"], str):
                tool["dependencies"] = json.loads(tool["dependencies"])
        
        return tool
    
    async def get_available_tools(
        self,
        user_id: str,
        include_shared: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        Gets tools available to a user:
        - Tools created by user
        - Shared tools (if include_shared=True)
        - System tools
        """
        query = """
            SELECT tool_id, tool_name, tool_description, dependencies,
                   created_by, is_shared, is_system_tool, parent_tool_id, version
            FROM generated_tools
            WHERE status = 'active'
            AND (
                created_by = $1
                OR (is_shared = true AND $2 = true)
                OR is_system_tool = true
            )
            ORDER BY tool_name, version DESC
        """
        
        tools = await fetch_all(query, user_id, include_shared)
        
        # Parse JSON dependencies
        for tool in tools:
            if tool.get("dependencies"):
                if isinstance(tool["dependencies"], str):
                    tool["dependencies"] = json.loads(tool["dependencies"])
        
        return tools
    
    async def search_tools(
        self,
        user_id: str,
        query: str,
        include_shared: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        Search tools by name or description.
        """
        sql_query = """
            SELECT tool_id, tool_name, tool_description, dependencies,
                   created_by, is_shared, is_system_tool, parent_tool_id, version
            FROM generated_tools
            WHERE status = 'active'
            AND (
                created_by = $1
                OR (is_shared = true AND $2 = true)
                OR is_system_tool = true
            )
            AND (
                tool_name ILIKE $3
                OR tool_description ILIKE $3
            )
            ORDER BY tool_name, version DESC
        """
        
        search_pattern = f"%{query}%"
        tools = await fetch_all(sql_query, user_id, include_shared, search_pattern)
        
        # Parse JSON dependencies
        for tool in tools:
            if tool.get("dependencies"):
                if isinstance(tool["dependencies"], str):
                    tool["dependencies"] = json.loads(tool["dependencies"])
        
        return tools
    
    async def _find_tool_by_name(
        self,
        tool_name: str,
        user_id: str,
    ) -> Optional[Dict[str, Any]]:
        """Find tool by name for a user."""
        return await fetch_one(
            """
            SELECT tool_id, tool_name, version
            FROM generated_tools
            WHERE tool_name = $1 AND created_by = $2 AND status = 'active'
            ORDER BY version DESC
            LIMIT 1
            """,
            tool_name,
            user_id,
        )
    
    async def _find_user_fork(
        self,
        parent_tool_id: str,
        user_id: str,
    ) -> Optional[Dict[str, Any]]:
        """Find user's fork of a parent tool."""
        return await fetch_one(
            """
            SELECT tool_id, tool_name, tool_code
            FROM generated_tools
            WHERE parent_tool_id = $1 AND created_by = $2 AND status = 'active'
            ORDER BY version DESC
            LIMIT 1
            """,
            parent_tool_id,
            user_id,
        )
    
    async def _update_tool(
        self,
        tool_id: str,
        tool_code: str,
    ) -> None:
        """Update tool code."""
        await execute_sql(
            """
            UPDATE generated_tools
            SET tool_code = $1, updated_at = CURRENT_TIMESTAMP
            WHERE tool_id = $2
            """,
            tool_code,
            tool_id,
        )
    
    async def get_agent_generated_tools(
        self,
        agent_id: str,
    ) -> List[Dict[str, Any]]:
        """
        Gets all generated tools used by an agent.
        """
        tools = await fetch_all(
            """
            SELECT atu.tool_id, atu.tool_name, atu.is_forked, atu.user_fork_id,
                   gt.tool_code, gt.tool_description, gt.dependencies,
                   gt.created_by, gt.is_shared, gt.parent_tool_id
            FROM agent_tool_usage atu
            JOIN generated_tools gt ON atu.tool_id = gt.tool_id
            WHERE atu.agent_id = $1
            AND gt.status = 'active'
            """,
            agent_id,
        )
        
        # Parse JSON dependencies
        for tool in tools:
            if tool.get("dependencies"):
                if isinstance(tool["dependencies"], str):
                    tool["dependencies"] = json.loads(tool["dependencies"])
        
        return tools

