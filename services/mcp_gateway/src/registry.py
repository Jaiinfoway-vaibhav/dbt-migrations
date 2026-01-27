"""
MCP Registry - Service discovery and management for MCP servers.

Refactored to use modular server configurations from:
- servers/tier1_servers.py: Primary production servers
- servers/tier2_servers.py: Secondary servers
- servers/demo_servers.py: Demo/hardcoded servers
- servers/open_source_servers.py: Official & community MCP servers (stdio-based)
"""

import logging
import os
from datetime import datetime
from typing import Any

import redis.asyncio as redis

logger = logging.getLogger(__name__)


class MCPServerInfo:
    """Information about a registered MCP server."""

    def __init__(
        self,
        name: str,
        version: str,
        description: str,
        endpoint: str,
        transport: str = "http",
        tools: list[dict[str, Any]] = None,
        resources: list[dict[str, Any]] = None,
        metadata: dict[str, Any] = None,
    ):
        self.name = name
        self.version = version
        self.description = description
        self.endpoint = endpoint
        self.transport = transport
        self.tools = tools or []
        self.resources = resources or []
        self.metadata = metadata or {}
        self.status = "available"
        self.last_health_check = datetime.utcnow()
        self.registered_at = datetime.utcnow()

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "endpoint": self.endpoint,
            "transport": self.transport,
            "tools": self.tools,
            "resources": self.resources,
            "metadata": self.metadata,
            "status": self.status,
            "last_health_check": self.last_health_check.isoformat(),
            "registered_at": self.registered_at.isoformat(),
        }


class MCPRegistry:
    """Central registry for MCP servers."""

    def __init__(self):
        self.servers: dict[str, MCPServerInfo] = {}
        self._redis: redis.Redis | None = None

    async def _get_redis(self) -> redis.Redis | None:
        """Get Redis connection for distributed registry."""
        if self._redis is None:
            redis_url = os.getenv("REDIS_URL")
            if redis_url:
                try:
                    self._redis = redis.from_url(redis_url)
                    await self._redis.ping()
                    logger.info("Connected to Redis for distributed registry")
                except Exception as e:
                    logger.warning(f"Redis not available, using in-memory registry: {e}")
                    self._redis = None
        return self._redis

    async def register(
        self,
        name: str,
        version: str,
        description: str,
        endpoint: str,
        transport: str = "http",
        tools: list[dict[str, Any]] = None,
        resources: list[dict[str, Any]] = None,
        metadata: dict[str, Any] = None,
    ) -> MCPServerInfo:
        """Register a new MCP server."""
        server = MCPServerInfo(
            name=name,
            version=version,
            description=description,
            endpoint=endpoint,
            transport=transport,
            tools=tools,
            resources=resources,
            metadata=metadata,
        )

        self.servers[name] = server

        # Also store in Redis if available
        redis_client = await self._get_redis()
        if redis_client:
            import json
            await redis_client.hset(
                "mcp:servers",
                name,
                json.dumps(server.to_dict()),
            )

        logger.info(f"Registered MCP server: {name} with {len(tools or [])} tools")
        return server

    async def unregister(self, name: str) -> bool:
        """Unregister an MCP server."""
        if name in self.servers:
            del self.servers[name]

            redis_client = await self._get_redis()
            if redis_client:
                await redis_client.hdel("mcp:servers", name)

            logger.info(f"Unregistered MCP server: {name}")
            return True
        return False

    async def get_server(self, name: str) -> dict[str, Any] | None:
        """Get server information by name."""
        if name in self.servers:
            return self.servers[name].to_dict()
        return None

    async def list_servers(self) -> list[dict[str, Any]]:
        """List all registered servers."""
        return [server.to_dict() for server in self.servers.values()]

    async def list_all_tools(self) -> list[dict[str, Any]]:
        """List all tools from all servers."""
        all_tools = []
        for server in self.servers.values():
            for tool in server.tools:
                all_tools.append({
                    "server": server.name,
                    "server_status": server.status,
                    **tool,
                })
        return all_tools

    async def list_all_resources(self) -> list[dict[str, Any]]:
        """List all resources from all servers."""
        all_resources = []
        for server in self.servers.values():
            for resource in server.resources:
                all_resources.append({
                    "server": server.name,
                    **resource,
                })
        return all_resources

    async def search_tools(
        self, query: str, category: str | None = None
    ) -> list[dict[str, Any]]:
        """Search for tools by name or description."""
        query_lower = query.lower()
        results = []

        for server in self.servers.values():
            if category and server.metadata.get("category") != category:
                continue

            for tool in server.tools:
                tool_name = tool.get("name", "").lower()
                tool_desc = tool.get("description", "").lower()

                if query_lower in tool_name or query_lower in tool_desc:
                    results.append({
                        "server": server.name,
                        **tool,
                    })

        return results

    async def find_tool_server(self, tool_name: str) -> str | None:
        """Find which server provides a specific tool."""
        for server in self.servers.values():
            for tool in server.tools:
                if tool.get("name") == tool_name:
                    return server.name
        return None

    async def update_server_status(
        self, name: str, status: str
    ) -> bool:
        """Update the status of a server."""
        if name in self.servers:
            self.servers[name].status = status
            self.servers[name].last_health_check = datetime.utcnow()
            return True
        return False

    async def load_default_servers(self, include_open_source: bool = True):
        """
        Load default server configurations from modular files.
        
        Server configurations are organized in:
        - servers/tier1_servers.py: Primary production servers (8 servers)
        - servers/tier2_servers.py: Secondary servers (8 servers)
        - servers/demo_servers.py: Demo/hardcoded servers (5 servers)
        - servers/open_source_servers.py: Official & community MCP servers (stdio-based)
        
        Args:
            include_open_source: Whether to include stdio-based open-source servers
        """
        try:
            # Import modular server configurations
            from .servers import ALL_SERVERS, OPEN_SOURCE_SERVERS
            
            servers_to_load = ALL_SERVERS
            if include_open_source:
                servers_to_load = ALL_SERVERS + OPEN_SOURCE_SERVERS
            
            for server_config in servers_to_load:
                await self.register(**server_config)
            
            logger.info(f"✅ Loaded {len(servers_to_load)} MCP servers from modular configuration")
            
            # Log by tier
            tier1_count = len([s for s in ALL_SERVERS if s.get("metadata", {}).get("tier") == 1])
            tier2_count = len([s for s in ALL_SERVERS if s.get("metadata", {}).get("tier") == 2])
            demo_count = len([s for s in ALL_SERVERS if s.get("metadata", {}).get("hardcoded")])
            open_source_count = len(OPEN_SOURCE_SERVERS) if include_open_source else 0
            
            logger.info(f"   📦 Tier 1 (Production): {tier1_count} servers")
            logger.info(f"   📦 Tier 2 (Secondary): {tier2_count} servers")
            logger.info(f"   📦 Demo (Hardcoded): {demo_count} servers")
            if include_open_source:
                logger.info(f"   📦 Open Source (stdio): {open_source_count} servers")
            
        except ImportError as e:
            logger.error(f"Failed to import server configurations: {e}")
            logger.warning("Falling back to empty server list")
        except Exception as e:
            logger.exception(f"Error loading default servers: {e}")
