"""
Tier 1 MCP Servers - Primary Production Servers

These are the core MCP servers that should be fully implemented and tested:
- database-mcp: SQL database operations
- github-mcp: GitHub integration
- gmail-mcp: Gmail email operations
- slack-mcp: Slack messaging
- zoom-mcp: Zoom meetings
- zoho-mail-mcp: Zoho Mail operations
- clickup-mcp: ClickUp task management
- calendar-mcp: Calendar operations (Google Calendar)
"""

import os

TIER1_SERVERS = [
    {
        "name": "database-mcp",
        "version": "1.0.0",
        "description": "Database operations MCP server - execute queries and generate SQL from natural language",
        "endpoint": os.getenv("DATABASE_MCP_URL", "http://localhost:8783"),
        "transport": "http",
        "tools": [
            {
                "name": "execute_query",
                "description": "Execute a SQL query against the database. Supports all query types (SELECT, INSERT, UPDATE, DELETE, DROP, CREATE, ALTER, etc.). Returns query results or execution status.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "The SQL query to execute"},
                        "schema_name": {"type": "string", "description": "Schema name (default: public)", "default": "public"},
                        "timeout": {"type": "integer", "description": "Query timeout in seconds", "default": 60},
                    },
                    "required": ["query"],
                },
            },
            {
                "name": "create_sql_query",
                "description": "Generate a SQL query from natural language description using LLM with automatic schema context retrieval.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "query_description": {"type": "string", "description": "Natural language description of what you want to query"},
                        "schema_name": {"type": "string", "description": "Schema name (default: public)", "default": "public"},
                        "table_names": {"type": "array", "items": {"type": "string"}, "description": "Specific tables to include"},
                        "query_type": {"type": "string", "enum": ["SELECT", "INSERT", "UPDATE", "DELETE"], "default": "SELECT"},
                    },
                    "required": ["query_description"],
                },
            },
        ],
        "resources": [
            {"uri": "db://schemas", "name": "Database Schemas"},
        ],
        "metadata": {"category": "infrastructure", "requires_auth": False, "tier": 1},
    },
    {
        "name": "github-mcp",
        "version": "1.0.0",
        "description": "GitHub integration MCP server - repos, issues, PRs, commits",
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
        "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "github", "tier": 1},
    },
    {
        "name": "gmail-mcp",
        "version": "1.0.0",
        "description": "Gmail integration MCP server via Nango OAuth",
        "endpoint": os.getenv("GMAIL_MCP_URL", "http://localhost:8771"),
        "transport": "http",
        "tools": [
            {"name": "list_messages", "description": "List Gmail messages with optional filters. Use max_results=100-500 for 'all emails' queries."},
            {"name": "get_message", "description": "Get a specific Gmail message by ID"},
            {"name": "send_email", "description": "Send an email via Gmail"},
            {"name": "search_emails", "description": "Search emails using Gmail query syntax (e.g., 'newer_than:1d')"},
            {"name": "get_labels", "description": "Get all Gmail labels"},
            {"name": "reply_to_email", "description": "Reply to a specific Gmail message"},
            {"name": "archive_email", "description": "Archive a Gmail message by removing it from the INBOX"},
            {"name": "modify_message", "description": "Modify a Gmail message's labels or read status"},
        ],
        "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "google-mail", "tier": 1},
    },
    {
        "name": "slack-mcp",
        "version": "1.0.0",
        "description": "Slack integration MCP server",
        "endpoint": os.getenv("SLACK_MCP_URL", "http://localhost:8773"),
        "transport": "http",
        "tools": [
            {"name": "send_message", "description": "Send a Slack message to a channel"},
            {"name": "list_channels", "description": "List Slack channels in the workspace"},
            {"name": "get_channel_history", "description": "Get channel message history"},
            {"name": "search_messages", "description": "Search Slack messages"},
            {"name": "list_users", "description": "List all users in the Slack workspace"},
            {"name": "get_user_info", "description": "Get information about a Slack user"},
            {"name": "invite_user_to_channel", "description": "Invite a user to a Slack channel"},
        ],
        "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "slack", "tier": 1},
    },
    {
        "name": "zoom-mcp",
        "version": "1.0.0",
        "description": "Zoom integration MCP server - meetings, recordings, transcripts",
        "endpoint": os.getenv("ZOOM_MCP_URL", "http://localhost:8775"),
        "transport": "http",
        "tools": [
            {"name": "list_meetings", "description": "List Zoom meetings with optional date range filtering"},
            {"name": "get_meeting", "description": "Get meeting details"},
            {"name": "create_meeting", "description": "Create a new Zoom meeting"},
            {"name": "list_recordings", "description": "List meeting recordings (max 27 days date range)"},
            {"name": "get_recording", "description": "Get meeting recording details"},
            {"name": "get_meeting_attendance", "description": "Get per-user attendance data for meetings"},
            {"name": "get_meeting_transcript", "description": "Get meeting transcripts/notes"},
            {"name": "add_meeting_participants", "description": "Add participants (registrants) to a scheduled meeting"},
            {"name": "get_user_profile", "description": "Get Zoom user profile information"},
            {"name": "list_past_meetings", "description": "List past meetings with optional date range filtering"},
        ],
        "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "zoom", "tier": 1},
    },
    {
        "name": "zoho-mail-mcp",
        "version": "1.0.0",
        "description": "Zoho Mail integration MCP server via Nango OAuth",
        "endpoint": os.getenv("ZOHO_MAIL_MCP_URL", "http://localhost:8781"),
        "transport": "http",
        "tools": [
            {"name": "list_messages", "description": "List Zoho Mail messages from inbox or folder"},
            {"name": "get_message", "description": "Get a specific Zoho Mail message by ID"},
            {"name": "send_email", "description": "Send an email via Zoho Mail"},
            {"name": "search_emails", "description": "Search emails in Zoho Mail"},
            {"name": "get_folders", "description": "Get all Zoho Mail folders"},
            {"name": "get_account_info", "description": "Get Zoho Mail account information"},
        ],
        "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "zoho-mail", "tier": 1},
    },
    {
        "name": "clickup-mcp",
        "version": "1.0.0",
        "description": "ClickUp integration MCP server - tasks, workspaces, lists",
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
        "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "clickup", "tier": 1},
    },
    {
        "name": "google-calendar-mcp",
        "version": "1.0.0",
        "description": "Google Calendar integration MCP server",
        "endpoint": os.getenv("CALENDAR_MCP_URL", "http://localhost:8782"),
        "transport": "http",
        "tools": [
            {"name": "list_events", "description": "List calendar events within a date range"},
            {"name": "get_event", "description": "Get event details by ID"},
            {"name": "create_event", "description": "Create a new calendar event"},
            {"name": "update_event", "description": "Update an existing calendar event"},
            {"name": "delete_event", "description": "Delete a calendar event"},
            {"name": "search_events", "description": "Search calendar events by query"},
            {"name": "list_calendars", "description": "List all calendars for the user"},
        ],
        "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "google-calendar", "tier": 1},
    },
]

