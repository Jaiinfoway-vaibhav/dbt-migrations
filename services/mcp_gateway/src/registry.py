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
                "endpoint": os.getenv("GITHUB_MCP_URL", "http://localhost:8772"),
                "transport": "http",
                "tools": [
                    {"name": "list_repos", "description": "List repositories for the authenticated user"},
                    {"name": "get_repo", "description": "Get repository details"},
                    {"name": "get_user", "description": "Get authenticated user's profile"},
                    {"name": "list_issues", "description": "List issues for a repository"},
                    {"name": "create_issue", "description": "Create a GitHub issue"},
                    {"name": "list_pull_requests", "description": "List pull requests for a repository"},
                    {"name": "get_pull_request", "description": "Get pull request details"},
                    {"name": "get_pr_reviews", "description": "Get all reviews for a pull request"},
                    {"name": "get_commits", "description": "Get commit history for a repository with optional date filtering"},
                    {"name": "add_collaborator", "description": "Add a collaborator to a repository"},
                    {"name": "search_code", "description": "Search code across GitHub repositories"},
                ],
                "metadata": {"category": "integration", "requires_auth": True},
            },
            {
                "name": "slack-mcp",
                "version": "1.0.0",
                "description": "Slack integration MCP server",
                "endpoint": os.getenv("SLACK_MCP_URL", "http://localhost:8773"),
                "transport": "http",
                "tools": [
                    {"name": "send_message", "description": "Send a Slack message"},
                    {"name": "list_channels", "description": "List Slack channels"},
                    {"name": "get_channel_history", "description": "Get channel message history"},
                    {"name": "search_messages", "description": "Search Slack messages"},
                    {"name": "list_users", "description": "List all users in the Slack workspace"},
                    {"name": "get_user_info", "description": "Get information about a Slack user"},
                    {"name": "invite_user_to_channel", "description": "Invite a user to a Slack channel"},
                ],
                "metadata": {"category": "integration", "requires_auth": True},
            },
            {
                "name": "teams-mcp",
                "version": "1.0.0",
                "description": "Microsoft Teams integration MCP server",
                "endpoint": os.getenv("TEAMS_MCP_URL", "http://localhost:8774"),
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
                "endpoint": None if os.getenv("MCP_GMAIL_ENABLED", "false").lower() == "true" else os.getenv("GMAIL_MCP_URL", "http://localhost:8771"),
                "transport": "stdio" if os.getenv("MCP_GMAIL_ENABLED", "false").lower() == "true" else "http",
                "tools": [
                    {"name": "list_messages", "description": "List Gmail messages with optional filters"},
                    {"name": "get_message", "description": "Get a specific Gmail message by ID"},
                    {"name": "send_email", "description": "Send an email via Gmail"},
                    {"name": "search_emails", "description": "Search emails using Gmail query syntax"},
                    {"name": "get_labels", "description": "Get all Gmail labels"},
                    {"name": "reply_to_email", "description": "Reply to a specific Gmail message"},
                    {"name": "archive_email", "description": "Archive a Gmail message by removing it from the INBOX"},
                    {"name": "modify_message", "description": "Modify a Gmail message's labels or read status"},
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
                "endpoint": os.getenv("DRIVE_MCP_URL", "http://localhost:8779"),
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
                "endpoint": os.getenv("CLICKUP_MCP_URL", "http://localhost:8776"),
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
                "endpoint": os.getenv("AZURE_DEVOPS_MCP_URL", "http://localhost:8780"),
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
                "endpoint": os.getenv("ZOOM_MCP_URL", "http://localhost:8775"),
                "transport": "http",
                "tools": [
                    {"name": "list_meetings", "description": "List Zoom meetings with optional date range filtering"},
                    {"name": "get_meeting", "description": "Get meeting details"},
                    {"name": "create_meeting", "description": "Create a new Zoom meeting"},
                    {"name": "list_recordings", "description": "List meeting recordings with date range (max 27 days difference)"},
                    {"name": "get_recording", "description": "Get meeting recording details"},
                    {"name": "get_meeting_attendance", "description": "Get per-user attendance data for meetings"},
                    {"name": "get_meeting_transcript", "description": "Get meeting transcripts/notes"},
                    {"name": "add_meeting_participants", "description": "Add participants (registrants) to a scheduled meeting"},
                    {"name": "get_user_profile", "description": "Get Zoom user profile information"},
                    {"name": "list_past_meetings", "description": "List past meetings with optional date range filtering"},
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
                "endpoint": os.getenv("JIRA_MCP_URL", "http://localhost:8778"),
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
                "endpoint": os.getenv("NOTION_MCP_URL", "http://localhost:8777"),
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
            # HARDCODED MCPs FOR DEMO - These simulate real integrations
            {
                "name": "google-docs-mcp",
                "version": "1.0.0",
                "description": "Google Docs integration MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "create_document", "description": "Create a new Google Doc with specified content"},
                    {"name": "get_document", "description": "Get Google Doc content by ID"},
                    {"name": "update_document", "description": "Update Google Doc content"},
                    {"name": "search_documents", "description": "Search Google Docs by title or content"},
                    {"name": "export_document", "description": "Export Google Doc to PDF, DOCX, or other formats"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "google", "hardcoded": True},
            },
            {
                "name": "sharepoint-mcp",
                "version": "1.0.0",
                "description": "Microsoft SharePoint integration MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "list_sites", "description": "List SharePoint sites"},
                    {"name": "list_documents", "description": "List documents in a SharePoint library"},
                    {"name": "get_document", "description": "Get document content from SharePoint"},
                    {"name": "search_documents", "description": "Search documents across SharePoint sites"},
                    {"name": "upload_document", "description": "Upload document to SharePoint"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "microsoft", "hardcoded": True},
            },
            {
                "name": "onedrive-mcp",
                "version": "1.0.0",
                "description": "Microsoft OneDrive integration MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "list_files", "description": "List OneDrive files and folders"},
                    {"name": "get_file", "description": "Get file content from OneDrive"},
                    {"name": "search_files", "description": "Search files in OneDrive"},
                    {"name": "upload_file", "description": "Upload file to OneDrive"},
                    {"name": "download_file", "description": "Download file from OneDrive"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "microsoft", "hardcoded": True},
            },
            {
                "name": "salesforce-mcp",
                "version": "1.0.0",
                "description": "Salesforce CRM integration MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "query_leads", "description": "Query Salesforce leads with SOQL"},
                    {"name": "query_opportunities", "description": "Query sales opportunities"},
                    {"name": "query_accounts", "description": "Query account records"},
                    {"name": "query_contacts", "description": "Query contact records"},
                    {"name": "create_lead", "description": "Create a new lead in Salesforce"},
                    {"name": "update_opportunity", "description": "Update opportunity stage or details"},
                    {"name": "search_records", "description": "Search across multiple Salesforce objects"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "salesforce", "hardcoded": True},
            },
            {
                "name": "hubspot-mcp",
                "version": "1.0.0",
                "description": "HubSpot CRM integration MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "get_contacts", "description": "Get HubSpot contacts"},
                    {"name": "get_deals", "description": "Get sales deals"},
                    {"name": "get_companies", "description": "Get company records"},
                    {"name": "create_contact", "description": "Create a new contact"},
                    {"name": "update_deal", "description": "Update deal stage or properties"},
                    {"name": "search_crm", "description": "Search across CRM objects"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "hubspot", "hardcoded": True},
            },
            {
                "name": "zendesk-mcp",
                "version": "1.0.0",
                "description": "Zendesk support ticket system MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "list_tickets", "description": "List support tickets"},
                    {"name": "get_ticket", "description": "Get ticket details"},
                    {"name": "create_ticket", "description": "Create a new support ticket"},
                    {"name": "update_ticket", "description": "Update ticket status or priority"},
                    {"name": "add_comment", "description": "Add comment to ticket"},
                    {"name": "search_tickets", "description": "Search tickets by query"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "zendesk", "hardcoded": True},
            },
            {
                "name": "intercom-mcp",
                "version": "1.0.0",
                "description": "Intercom customer messaging platform MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "list_conversations", "description": "List customer conversations"},
                    {"name": "get_conversation", "description": "Get conversation details"},
                    {"name": "send_message", "description": "Send message to customer"},
                    {"name": "search_users", "description": "Search users in Intercom"},
                    {"name": "get_user", "description": "Get user profile"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "intercom", "hardcoded": True},
            },
            {
                "name": "confluence-mcp",
                "version": "1.0.0",
                "description": "Atlassian Confluence wiki MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "search_pages", "description": "Search Confluence pages"},
                    {"name": "get_page", "description": "Get page content"},
                    {"name": "create_page", "description": "Create a new page"},
                    {"name": "update_page", "description": "Update page content"},
                    {"name": "list_spaces", "description": "List Confluence spaces"},
                    {"name": "get_page_comments", "description": "Get comments on a page"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "confluence", "hardcoded": True},
            },
            {
                "name": "airtable-mcp",
                "version": "1.0.0",
                "description": "Airtable database MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "list_bases", "description": "List Airtable bases"},
                    {"name": "list_tables", "description": "List tables in a base"},
                    {"name": "list_records", "description": "List records from a table"},
                    {"name": "get_record", "description": "Get a specific record"},
                    {"name": "create_record", "description": "Create a new record"},
                    {"name": "update_record", "description": "Update an existing record"},
                    {"name": "search_records", "description": "Search records with filters"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "airtable", "hardcoded": True},
            },
            {
                "name": "asana-mcp",
                "version": "1.0.0",
                "description": "Asana project management MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "list_workspaces", "description": "List Asana workspaces"},
                    {"name": "list_projects", "description": "List projects in workspace"},
                    {"name": "list_tasks", "description": "List tasks in a project"},
                    {"name": "get_task", "description": "Get task details"},
                    {"name": "create_task", "description": "Create a new task"},
                    {"name": "update_task", "description": "Update task status or details"},
                    {"name": "search_tasks", "description": "Search tasks"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "asana", "hardcoded": True},
            },
            {
                "name": "trello-mcp",
                "version": "1.0.0",
                "description": "Trello board management MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "list_boards", "description": "List Trello boards"},
                    {"name": "list_lists", "description": "List lists on a board"},
                    {"name": "list_cards", "description": "List cards in a list"},
                    {"name": "get_card", "description": "Get card details"},
                    {"name": "create_card", "description": "Create a new card"},
                    {"name": "update_card", "description": "Update card details"},
                    {"name": "move_card", "description": "Move card to different list"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "trello", "hardcoded": True},
            },
            {
                "name": "quickbooks-mcp",
                "version": "1.0.0",
                "description": "QuickBooks accounting MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "get_invoices", "description": "Get invoices list"},
                    {"name": "get_invoice", "description": "Get invoice details"},
                    {"name": "create_invoice", "description": "Create a new invoice"},
                    {"name": "get_expenses", "description": "Get expense records"},
                    {"name": "get_customers", "description": "Get customer list"},
                    {"name": "get_vendors", "description": "Get vendor list"},
                    {"name": "query_transactions", "description": "Query financial transactions"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "quickbooks", "hardcoded": True},
            },
            {
                "name": "xero-mcp",
                "version": "1.0.0",
                "description": "Xero accounting MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "get_invoices", "description": "Get invoices from Xero"},
                    {"name": "get_contacts", "description": "Get contacts (customers/suppliers)"},
                    {"name": "get_accounts", "description": "Get chart of accounts"},
                    {"name": "get_bank_transactions", "description": "Get bank transactions"},
                    {"name": "create_invoice", "description": "Create a new invoice"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "xero", "hardcoded": True},
            },
            {
                "name": "stripe-mcp",
                "version": "1.0.0",
                "description": "Stripe payment processing MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "list_customers", "description": "List Stripe customers"},
                    {"name": "get_customer", "description": "Get customer details"},
                    {"name": "list_charges", "description": "List payment charges"},
                    {"name": "list_subscriptions", "description": "List subscriptions"},
                    {"name": "create_payment_intent", "description": "Create a payment intent"},
                    {"name": "search_transactions", "description": "Search payment transactions"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "hardcoded": True},
            },
            {
                "name": "shopify-mcp",
                "version": "1.0.0",
                "description": "Shopify e-commerce MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "list_products", "description": "List products in store"},
                    {"name": "get_product", "description": "Get product details"},
                    {"name": "list_orders", "description": "List customer orders"},
                    {"name": "get_order", "description": "Get order details"},
                    {"name": "list_customers", "description": "List customers"},
                    {"name": "update_inventory", "description": "Update product inventory"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "shopify", "hardcoded": True},
            },
            {
                "name": "twitter-mcp",
                "version": "1.0.0",
                "description": "Twitter (X) social media MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "post_tweet", "description": "Post a tweet"},
                    {"name": "search_tweets", "description": "Search tweets by query"},
                    {"name": "get_user_tweets", "description": "Get tweets from a user"},
                    {"name": "get_mentions", "description": "Get mentions of user"},
                    {"name": "get_trending", "description": "Get trending topics"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "twitter", "hardcoded": True},
            },
            {
                "name": "linkedin-mcp",
                "version": "1.0.0",
                "description": "LinkedIn professional network MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "get_profile", "description": "Get LinkedIn profile"},
                    {"name": "post_update", "description": "Post status update"},
                    {"name": "search_people", "description": "Search LinkedIn profiles"},
                    {"name": "search_companies", "description": "Search companies"},
                    {"name": "get_connections", "description": "Get user connections"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "linkedin", "hardcoded": True},
            },
            {
                "name": "calendly-mcp",
                "version": "1.0.0",
                "description": "Calendly scheduling MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "list_events", "description": "List scheduled events"},
                    {"name": "get_event", "description": "Get event details"},
                    {"name": "list_event_types", "description": "List available event types"},
                    {"name": "get_availability", "description": "Get availability slots"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "calendly", "hardcoded": True},
            },
            {
                "name": "mailchimp-mcp",
                "version": "1.0.0",
                "description": "Mailchimp email marketing MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "list_campaigns", "description": "List email campaigns"},
                    {"name": "get_campaign", "description": "Get campaign details"},
                    {"name": "list_audiences", "description": "List email audiences"},
                    {"name": "add_subscriber", "description": "Add subscriber to audience"},
                    {"name": "get_campaign_reports", "description": "Get campaign performance reports"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "mailchimp", "hardcoded": True},
            },
            {
                "name": "sendgrid-mcp",
                "version": "1.0.0",
                "description": "SendGrid transactional email MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "send_email", "description": "Send transactional email"},
                    {"name": "get_email_stats", "description": "Get email delivery statistics"},
                    {"name": "validate_email", "description": "Validate email address"},
                    {"name": "list_templates", "description": "List email templates"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "hardcoded": True},
            },
            {
                "name": "twilio-mcp",
                "version": "1.0.0",
                "description": "Twilio SMS and voice MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "send_sms", "description": "Send SMS message"},
                    {"name": "send_whatsapp", "description": "Send WhatsApp message"},
                    {"name": "make_call", "description": "Initiate phone call"},
                    {"name": "get_message_status", "description": "Get SMS delivery status"},
                    {"name": "list_messages", "description": "List sent messages"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "hardcoded": True},
            },
            {
                "name": "docusign-mcp",
                "version": "1.0.0",
                "description": "DocuSign e-signature MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "send_envelope", "description": "Send document for signature"},
                    {"name": "get_envelope_status", "description": "Get signature status"},
                    {"name": "list_envelopes", "description": "List envelopes"},
                    {"name": "get_document", "description": "Get signed document"},
                    {"name": "void_envelope", "description": "Cancel envelope"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "docusign", "hardcoded": True},
            },
            {
                "name": "dropbox-mcp",
                "version": "1.0.0",
                "description": "Dropbox cloud storage MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "list_folder", "description": "List folder contents"},
                    {"name": "get_file", "description": "Get file metadata"},
                    {"name": "download_file", "description": "Download file content"},
                    {"name": "upload_file", "description": "Upload file"},
                    {"name": "search_files", "description": "Search files"},
                    {"name": "share_link", "description": "Create shared link"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "dropbox", "hardcoded": True},
            },
            {
                "name": "box-mcp",
                "version": "1.0.0",
                "description": "Box cloud storage MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "list_folder", "description": "List folder items"},
                    {"name": "get_file_info", "description": "Get file information"},
                    {"name": "download_file", "description": "Download file"},
                    {"name": "upload_file", "description": "Upload file"},
                    {"name": "search", "description": "Search Box content"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "box", "hardcoded": True},
            },
            {
                "name": "epic-ehr-mcp",
                "version": "1.0.0",
                "description": "Epic EHR (Electronic Health Records) MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "get_patient", "description": "Get patient demographics"},
                    {"name": "search_patients", "description": "Search patients by name or MRN"},
                    {"name": "get_encounters", "description": "Get patient encounters/visits"},
                    {"name": "get_medications", "description": "Get patient medication list"},
                    {"name": "get_allergies", "description": "Get patient allergies"},
                    {"name": "get_conditions", "description": "Get patient diagnoses/conditions"},
                    {"name": "get_observations", "description": "Get patient vitals and lab results"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "compliance": "HIPAA", "hardcoded": True},
            },
            {
                "name": "cerner-ehr-mcp",
                "version": "1.0.0",
                "description": "Cerner EHR (Electronic Health Records) MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "get_patient", "description": "Get patient information"},
                    {"name": "search_patients", "description": "Search patients"},
                    {"name": "get_appointments", "description": "Get patient appointments"},
                    {"name": "get_medications", "description": "Get medication orders"},
                    {"name": "get_lab_results", "description": "Get laboratory results"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "compliance": "HIPAA", "hardcoded": True},
            },
            {
                "name": "brave-search-mcp",
                "version": "1.0.0",
                "description": "Brave Search web search MCP server",
                "endpoint": os.getenv("BRAVE_SEARCH_MCP_URL", "http://localhost:8025"),
                "transport": "http",
                "tools": [
                    {"name": "web_search", "description": "Search the web using Brave Search API"},
                    {"name": "local_search", "description": "Search for local businesses and places"},
                    {"name": "news_search", "description": "Search recent news articles"},
                ],
                "metadata": {"category": "search", "requires_auth": True},
            },
            {
                "name": "google-calendar-mcp",
                "version": "1.0.0",
                "description": "Google Calendar integration MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "list_events", "description": "List calendar events"},
                    {"name": "get_event", "description": "Get event details"},
                    {"name": "create_event", "description": "Create a new calendar event"},
                    {"name": "update_event", "description": "Update existing event"},
                    {"name": "delete_event", "description": "Delete an event"},
                    {"name": "search_events", "description": "Search calendar events"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "google", "hardcoded": True},
            },
            {
                "name": "outlook-calendar-mcp",
                "version": "1.0.0",
                "description": "Microsoft Outlook Calendar integration MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "list_events", "description": "List Outlook calendar events"},
                    {"name": "get_event", "description": "Get event details"},
                    {"name": "create_event", "description": "Create a new event"},
                    {"name": "update_event", "description": "Update event"},
                    {"name": "delete_event", "description": "Delete an event"},
                ],
                "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "microsoft", "hardcoded": True},
            },
            {
                "name": "pdf-tools-mcp",
                "version": "1.0.0",
                "description": "PDF document processing MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "extract_text", "description": "Extract text from PDF"},
                    {"name": "extract_tables", "description": "Extract tables from PDF"},
                    {"name": "extract_images", "description": "Extract images from PDF"},
                    {"name": "merge_pdfs", "description": "Merge multiple PDFs"},
                    {"name": "split_pdf", "description": "Split PDF into separate files"},
                    {"name": "pdf_to_images", "description": "Convert PDF pages to images"},
                ],
                "metadata": {"category": "utility", "hardcoded": True},
            },
            {
                "name": "ocr-mcp",
                "version": "1.0.0",
                "description": "OCR (Optical Character Recognition) MCP server - HARDCODED DEMO",
                "endpoint": "hardcoded",
                "transport": "hardcoded",
                "tools": [
                    {"name": "extract_text_from_image", "description": "Extract text from image using OCR"},
                    {"name": "extract_text_from_pdf", "description": "Extract text from scanned PDF"},
                    {"name": "detect_language", "description": "Detect language in image text"},
                ],
                "metadata": {"category": "utility", "hardcoded": True},
            },
        ]

        for server_config in default_servers:
            await self.register(**server_config)

        logger.info(f"Loaded {len(default_servers)} default MCP servers")
