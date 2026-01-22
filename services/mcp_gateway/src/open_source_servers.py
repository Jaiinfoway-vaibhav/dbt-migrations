"""
Open-Source MCP Servers Configuration

This module defines configurations for official and community MCP servers
that can be spawned on-demand for users.
"""

import os
from typing import Any

# Official Anthropic MCP Servers
# These require npm packages to be installed globally or via npx
OFFICIAL_MCP_SERVERS = {
    # ============ DATABASE SERVERS ============
    "postgres-mcp": {
        "name": "postgres-mcp",
        "display_name": "PostgreSQL",
        "description": "Execute read-only SQL queries against PostgreSQL databases",
        "transport": "stdio",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-postgres"],
        "env_template": {
            "DATABASE_URL": "{{connection_string}}"
        },
        "requires_auth": True,
        "auth_type": "connection_string",
        "category": "database",
        "tier": 1,
        "tools": [
            {"name": "query", "description": "Execute a read-only SQL query"},
            {"name": "list_tables", "description": "List all tables in the database"},
            {"name": "describe_table", "description": "Get the schema of a table"},
        ],
    },
    "sqlite-mcp": {
        "name": "sqlite-mcp",
        "display_name": "SQLite",
        "description": "Execute SQL queries against SQLite databases",
        "transport": "stdio",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-sqlite"],
        "env_template": {},
        "requires_auth": False,
        "auth_type": "none",
        "category": "database",
        "tier": 1,
        "tools": [
            {"name": "query", "description": "Execute a SQL query"},
            {"name": "list_tables", "description": "List all tables"},
            {"name": "describe_table", "description": "Get table schema"},
        ],
    },
    
    # ============ FILE SYSTEM ============
    "filesystem-mcp": {
        "name": "filesystem-mcp",
        "display_name": "Filesystem",
        "description": "Read and write files in allowed directories",
        "transport": "stdio",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-filesystem"],
        "env_template": {},
        "requires_auth": False,
        "auth_type": "none",
        "category": "storage",
        "tier": 1,
        "tools": [
            {"name": "read_file", "description": "Read a file's contents"},
            {"name": "write_file", "description": "Write content to a file"},
            {"name": "list_directory", "description": "List files in a directory"},
            {"name": "create_directory", "description": "Create a new directory"},
            {"name": "search_files", "description": "Search for files matching a pattern"},
            {"name": "get_file_info", "description": "Get file metadata"},
            {"name": "move_file", "description": "Move or rename a file"},
        ],
    },
    
    # ============ WEB & SEARCH ============
    "brave-search-mcp": {
        "name": "brave-search-mcp",
        "display_name": "Brave Search",
        "description": "Search the web using Brave Search API",
        "transport": "stdio",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-brave-search"],
        "env_template": {
            "BRAVE_API_KEY": "{{api_key}}"
        },
        "requires_auth": True,
        "auth_type": "api_key",
        "category": "search",
        "tier": 2,
        "tools": [
            {"name": "web_search", "description": "Search the web"},
            {"name": "local_search", "description": "Search for local businesses"},
        ],
    },
    "fetch-mcp": {
        "name": "fetch-mcp",
        "display_name": "Fetch (HTTP)",
        "description": "Make HTTP requests to fetch web content",
        "transport": "stdio",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-fetch"],
        "env_template": {},
        "requires_auth": False,
        "auth_type": "none",
        "category": "web",
        "tier": 1,
        "tools": [
            {"name": "fetch", "description": "Fetch content from a URL"},
        ],
    },
    
    # ============ BROWSER AUTOMATION ============
    "puppeteer-mcp": {
        "name": "puppeteer-mcp",
        "display_name": "Puppeteer (Browser)",
        "description": "Automate browser interactions with Puppeteer",
        "transport": "stdio",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-puppeteer"],
        "env_template": {},
        "requires_auth": False,
        "auth_type": "none",
        "category": "automation",
        "tier": 2,
        "tools": [
            {"name": "navigate", "description": "Navigate to a URL"},
            {"name": "screenshot", "description": "Take a screenshot"},
            {"name": "click", "description": "Click an element"},
            {"name": "fill", "description": "Fill a form field"},
            {"name": "select", "description": "Select from a dropdown"},
            {"name": "hover", "description": "Hover over an element"},
            {"name": "evaluate", "description": "Run JavaScript in the page"},
        ],
    },
    
    # ============ KNOWLEDGE & MEMORY ============
    "memory-mcp": {
        "name": "memory-mcp",
        "display_name": "Memory (Knowledge Graph)",
        "description": "Store and query a knowledge graph for persistent memory",
        "transport": "stdio",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-memory"],
        "env_template": {},
        "requires_auth": False,
        "auth_type": "none",
        "category": "ai",
        "tier": 1,
        "tools": [
            {"name": "create_entities", "description": "Create new entities"},
            {"name": "create_relations", "description": "Create relationships"},
            {"name": "add_observations", "description": "Add observations to entities"},
            {"name": "delete_entities", "description": "Delete entities"},
            {"name": "read_graph", "description": "Read the knowledge graph"},
            {"name": "search_nodes", "description": "Search for nodes"},
            {"name": "open_nodes", "description": "Open specific nodes"},
        ],
    },
    
    # ============ REASONING ============
    "sequentialthinking-mcp": {
        "name": "sequentialthinking-mcp",
        "display_name": "Sequential Thinking",
        "description": "Guided step-by-step reasoning for complex problems",
        "transport": "stdio",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-sequentialthinking"],
        "env_template": {},
        "requires_auth": False,
        "auth_type": "none",
        "category": "ai",
        "tier": 1,
        "tools": [
            {"name": "sequentialthinking", "description": "Perform sequential reasoning"},
        ],
    },
    
    # ============ CLOUD STORAGE ============
    "gdrive-mcp": {
        "name": "gdrive-mcp",
        "display_name": "Google Drive",
        "description": "Access Google Drive files and folders",
        "transport": "stdio",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-gdrive"],
        "env_template": {},
        "requires_auth": True,
        "auth_type": "oauth",
        "oauth_provider": "google",
        "category": "storage",
        "tier": 2,
        "tools": [
            {"name": "search_files", "description": "Search for files"},
            {"name": "read_file", "description": "Read file content"},
            {"name": "list_files", "description": "List files in a folder"},
        ],
    },
    
    # ============ MAPS & LOCATION ============
    "google-maps-mcp": {
        "name": "google-maps-mcp",
        "display_name": "Google Maps",
        "description": "Geocoding, directions, and place search",
        "transport": "stdio",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-google-maps"],
        "env_template": {
            "GOOGLE_MAPS_API_KEY": "{{api_key}}"
        },
        "requires_auth": True,
        "auth_type": "api_key",
        "category": "location",
        "tier": 2,
        "tools": [
            {"name": "geocode", "description": "Convert address to coordinates"},
            {"name": "reverse_geocode", "description": "Convert coordinates to address"},
            {"name": "search_places", "description": "Search for places"},
            {"name": "get_place_details", "description": "Get place details"},
            {"name": "get_directions", "description": "Get directions"},
            {"name": "distance_matrix", "description": "Calculate distances"},
        ],
    },
    
    # ============ MONITORING ============
    "sentry-mcp": {
        "name": "sentry-mcp",
        "display_name": "Sentry",
        "description": "Access Sentry error tracking and monitoring",
        "transport": "stdio",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-sentry"],
        "env_template": {
            "SENTRY_AUTH_TOKEN": "{{api_key}}",
            "SENTRY_ORG": "{{org}}"
        },
        "requires_auth": True,
        "auth_type": "api_key",
        "category": "monitoring",
        "tier": 2,
        "tools": [
            {"name": "list_issues", "description": "List Sentry issues"},
            {"name": "get_issue_details", "description": "Get issue details"},
            {"name": "list_projects", "description": "List Sentry projects"},
        ],
    },
}

# Community MCP Servers (from the ecosystem)
COMMUNITY_MCP_SERVERS = {
    "notion-mcp": {
        "name": "notion-mcp",
        "display_name": "Notion",
        "description": "Access Notion databases and pages",
        "transport": "stdio",
        "command": "npx",
        "args": ["-y", "@notionhq/mcp-server-notion"],
        "env_template": {
            "NOTION_API_TOKEN": "{{api_key}}"
        },
        "requires_auth": True,
        "auth_type": "api_key",
        "category": "productivity",
        "tier": 2,
        "tools": [],  # Discovered at runtime
    },
}

# Combined registry
ALL_OPEN_SOURCE_SERVERS = {
    **OFFICIAL_MCP_SERVERS,
    **COMMUNITY_MCP_SERVERS,
}


def get_server_config(server_name: str) -> dict[str, Any] | None:
    """Get configuration for an open-source MCP server."""
    return ALL_OPEN_SOURCE_SERVERS.get(server_name)


def list_available_open_source_servers() -> list[dict[str, Any]]:
    """List all available open-source MCP servers."""
    return [
        {
            "name": config["name"],
            "display_name": config["display_name"],
            "description": config["description"],
            "category": config.get("category", "other"),
            "requires_auth": config.get("requires_auth", False),
            "auth_type": config.get("auth_type", "none"),
            "tier": config.get("tier", 2),
            "tools_count": len(config.get("tools", [])),
            "is_official": server_name in OFFICIAL_MCP_SERVERS,
        }
        for server_name, config in ALL_OPEN_SOURCE_SERVERS.items()
    ]

