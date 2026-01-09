"""
MCP Registry - Service discovery and management for MCP servers.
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

    async def load_default_servers(self):
        """Load default server configurations from environment."""
        # Default internal services
        default_servers = [
            {
                "name": "database-mcp",
                "version": "1.0.0",
                "description": "Database operations MCP server - execute queries and generate SQL from natural language",
                "endpoint": os.getenv("DATABASE_MCP_URL", "http://localhost:8010"),
                "transport": "http",
                "tools": [
                    {
                        "name": "execute_query",
                        "description": "Execute a SQL query against the database. Supports all query types (SELECT, INSERT, UPDATE, DELETE, DROP, CREATE, ALTER, etc.). Returns query results or execution status. Parameters: query (required), schema_name (optional, default: public), timeout (optional, default: 60 seconds)."
                    },
                    {
                        "name": "create_sql_query",
                        "description": "Generate a SQL query from natural language description using LLM with automatic schema context retrieval. First retrieves database schema information, then uses LLM to generate appropriate SQL based on the description and schema. Parameters: query_description (required), schema_name (optional, default: public), table_names (optional array of specific tables), query_type (optional: SELECT, INSERT, UPDATE, DELETE, default: SELECT)."
                    },
                ],
                "resources": [
                    {"uri": "db://schemas", "name": "Database Schemas"},
                ],
                "metadata": {"category": "infrastructure", "requires_auth": False},
            },
            {
                "name": "github-mcp",
                "version": "1.0.0",
                "description": "GitHub integration MCP server",
                "endpoint": os.getenv("GITHUB_MCP_URL", "http://localhost:8766"),
                "transport": "http",
                "tools": [
                    {"name": "list_repos", "description": "List repositories for the authenticated user"},
                    {"name": "get_repo", "description": "Get repository details"},
                    {"name": "get_user", "description": "Get authenticated user's profile"},
                    {"name": "list_issues", "description": "List issues for a repository"},
                    {"name": "create_issue", "description": "Create a GitHub issue"},
                    {"name": "list_pull_requests", "description": "List pull requests for a repository"},
                    {"name": "search_code", "description": "Search code across GitHub repositories"},
                ],
                "metadata": {"category": "integration", "requires_auth": True},
            },
            {
                "name": "slack-mcp",
                "version": "1.0.0",
                "description": "Slack integration MCP server",
                "endpoint": os.getenv("SLACK_MCP_URL", "http://localhost:8012"),
                "transport": "http",
                "tools": [
                    {"name": "send_message", "description": "Send a Slack message"},
                    {"name": "list_channels", "description": "List Slack channels"},
                    {"name": "get_channel_history", "description": "Get channel message history"},
                    {"name": "search_messages", "description": "Search Slack messages"},
                ],
                "metadata": {"category": "integration", "requires_auth": True},
            },
            {
                "name": "teams-mcp",
                "version": "1.0.0",
                "description": "Microsoft Teams integration MCP server",
                "endpoint": os.getenv("TEAMS_MCP_URL", "http://localhost:8013"),
                "transport": "http",
                "tools": [
                    {"name": "send_channel_message", "description": "Send a Teams channel message"},
                    {"name": "list_teams", "description": "List Teams"},
                    {"name": "list_channels", "description": "List channels in a team"},
                    {"name": "get_channel_messages", "description": "Get channel messages"},
                ],
                "metadata": {"category": "integration", "requires_auth": True},
            },
            {
                "name": "gmail-mcp",
                "version": "1.0.0",
                "description": "Gmail integration MCP server via Nango OAuth",
                "endpoint": os.getenv("GMAIL_MCP_URL", "http://localhost:8014"),
                "transport": "http",
                "tools": [
                    {"name": "list_messages", "description": "List Gmail messages with optional filters"},
                    {"name": "get_message", "description": "Get a specific Gmail message by ID"},
                    {"name": "send_email", "description": "Send an email via Gmail"},
                    {"name": "search_emails", "description": "Search emails using Gmail query syntax"},
                    {"name": "get_labels", "description": "Get all Gmail labels"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "google"},
            },
            {
                "name": "zoho-mail-mcp",
                "version": "1.0.0",
                "description": "Zoho Mail integration MCP server via Nango OAuth",
                "endpoint": os.getenv("ZOHO_MAIL_MCP_URL", "http://localhost:8021"),
                "transport": "http",
                "tools": [
                    {"name": "list_messages", "description": "List Zoho Mail messages from inbox or folder"},
                    {"name": "get_message", "description": "Get a specific Zoho Mail message by ID"},
                    {"name": "send_email", "description": "Send an email via Zoho Mail"},
                    {"name": "search_emails", "description": "Search emails in Zoho Mail"},
                    {"name": "get_folders", "description": "Get all Zoho Mail folders"},
                    {"name": "get_account_info", "description": "Get Zoho Mail account information"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "zoho-mail"},
            },
            {
                "name": "drive-mcp",
                "version": "1.0.0",
                "description": "Google Drive integration MCP server",
                "endpoint": os.getenv("DRIVE_MCP_URL", "http://localhost:8015"),
                "transport": "http",
                "tools": [
                    {"name": "list_files", "description": "List Drive files"},
                    {"name": "get_file", "description": "Get file metadata"},
                    {"name": "download_file", "description": "Download file content"},
                    {"name": "search_files", "description": "Search files"},
                ],
                "metadata": {"category": "integration", "requires_auth": True},
            },
            {
                "name": "clickup-mcp",
                "version": "1.0.0",
                "description": "ClickUp integration MCP server",
                "endpoint": os.getenv("CLICKUP_MCP_URL", "http://localhost:8016"),
                "transport": "http",
                "tools": [
                    {"name": "list_workspaces", "description": "List all ClickUp workspaces (teams) the user belongs to"},
                    {"name": "list_spaces", "description": "List spaces in a workspace"},
                    {"name": "list_folders", "description": "List folders in a space"},
                    {"name": "list_lists", "description": "List lists in a folder or space"},
                    {"name": "list_tasks", "description": "List tasks in a list"},
                    {"name": "get_task", "description": "Get task details"},
                    {"name": "create_task", "description": "Create a new task"},
                    {"name": "update_task", "description": "Update a task"},
                    {"name": "get_my_tasks", "description": "Get tasks assigned to the authenticated user"},
                ],
                "metadata": {"category": "integration", "requires_auth": True},
            },
            {
                "name": "azure-devops-mcp",
                "version": "1.0.0",
                "description": "Azure DevOps integration MCP server",
                "endpoint": os.getenv("AZURE_DEVOPS_MCP_URL", "http://localhost:8017"),
                "transport": "http",
                "tools": [
                    {"name": "list_work_items", "description": "List work items"},
                    {"name": "get_work_item", "description": "Get work item details"},
                    {"name": "list_sprints", "description": "List sprints"},
                    {"name": "get_sprint", "description": "Get sprint details"},
                ],
                "metadata": {"category": "integration", "requires_auth": True},
            },
            {
                "name": "zoom-mcp",
                "version": "1.0.0",
                "description": "Zoom integration MCP server",
                "endpoint": os.getenv("ZOOM_MCP_URL", "http://localhost:8018"),
                "transport": "http",
                "tools": [
                    {"name": "list_meetings", "description": "List Zoom meetings"},
                    {"name": "get_meeting", "description": "Get meeting details"},
                    {"name": "get_recording", "description": "Get meeting recording"},
                    {"name": "get_transcript", "description": "Get meeting transcript"},
                ],
                "metadata": {"category": "integration", "requires_auth": True},
            },
            {
                "name": "neo4j-mcp",
                "version": "1.0.0",
                "description": "Neo4j knowledge graph MCP server",
                "endpoint": os.getenv("NEO4J_MCP_URL", "http://localhost:8019"),
                "transport": "http",
                "tools": [
                    {"name": "query_graph", "description": "Execute Cypher query"},
                    {"name": "find_entities", "description": "Find entities by name"},
                    {"name": "find_paths", "description": "Find paths between entities"},
                    {"name": "add_entity", "description": "Add an entity to the graph"},
                ],
                "metadata": {"category": "infrastructure"},
            },
            {
                "name": "chromadb-mcp",
                "version": "1.0.0",
                "description": "ChromaDB vector search MCP server",
                "endpoint": os.getenv("CHROMADB_MCP_URL", "http://localhost:8020"),
                "transport": "http",
                "tools": [
                    {"name": "search", "description": "Semantic vector search"},
                    {"name": "add_documents", "description": "Add documents to collection"},
                    {"name": "delete_documents", "description": "Delete documents"},
                    {"name": "get_collection_stats", "description": "Get collection statistics"},
                ],
                "metadata": {"category": "infrastructure"},
            },
            {
                "name": "jira-mcp",
                "version": "1.0.0",
                "description": "Jira integration MCP server via Nango OAuth",
                "endpoint": os.getenv("JIRA_MCP_URL", "http://localhost:8023"),
                "transport": "http",
                "tools": [
                    {"name": "list_projects", "description": "List Jira projects"},
                    {"name": "search_issues", "description": "Search issues using JQL"},
                    {"name": "get_issue", "description": "Get issue details"},
                    {"name": "create_issue", "description": "Create a new issue"},
                    {"name": "update_issue", "description": "Update an issue"},
                    {"name": "transition_issue", "description": "Transition issue status"},
                    {"name": "add_comment", "description": "Add a comment to an issue"},
                    {"name": "get_my_issues", "description": "Get issues assigned to current user"},
                    {"name": "list_sprints", "description": "List sprints for a board"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "jira"},
            },
            {
                "name": "notion-mcp",
                "version": "1.0.0",
                "description": "Notion integration MCP server via Nango OAuth",
                "endpoint": os.getenv("NOTION_MCP_URL", "http://localhost:8024"),
                "transport": "http",
                "tools": [
                    {"name": "search", "description": "Search Notion pages and databases"},
                    {"name": "get_page", "description": "Get a Notion page"},
                    {"name": "get_page_content", "description": "Get content blocks from a page"},
                    {"name": "create_page", "description": "Create a new page"},
                    {"name": "update_page", "description": "Update page properties"},
                    {"name": "query_database", "description": "Query a Notion database"},
                    {"name": "get_database", "description": "Get database schema"},
                    {"name": "append_block", "description": "Append content to a page"},
                    {"name": "list_users", "description": "List workspace users"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "notion"},
            },
        ]

        for server_config in default_servers:
            await self.register(**server_config)

        logger.info(f"Loaded {len(default_servers)} default MCP servers")
