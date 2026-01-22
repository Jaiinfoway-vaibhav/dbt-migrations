"""
Open-Source MCP Servers Configuration

These are official Anthropic MCP servers and community servers that can be
spawned as stdio processes on-demand.

Reference: https://github.com/modelcontextprotocol/servers

Unlike other servers which are HTTP-based, these use the stdio transport
and are managed by the process_manager.
"""

# Base URL is "stdio://" to indicate these are subprocess-based
STDIO_BASE = "stdio://"

OPEN_SOURCE_SERVERS = [
    # ============ OFFICIAL DATABASE SERVERS ============
    {
        "name": "postgres-mcp",
        "version": "1.0.0",
        "description": "Execute read-only SQL queries against PostgreSQL databases",
        "endpoint": f"{STDIO_BASE}@modelcontextprotocol/server-postgres",
        "transport": "stdio",
        "tools": [
            {
                "name": "query",
                "description": "Execute a read-only SQL query against the database",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "sql": {"type": "string", "description": "The SQL query to execute"}
                    },
                    "required": ["sql"]
                }
            },
        ],
        "resources": [],
        "metadata": {
            "tier": "open-source",
            "category": "database",
            "requires_auth": True,
            "auth_type": "connection_string",
            "env_var": "DATABASE_URL",
            "npm_package": "@modelcontextprotocol/server-postgres",
            "official": True,
        }
    },
    {
        "name": "sqlite-mcp",
        "version": "1.0.0",
        "description": "Execute SQL queries against SQLite databases",
        "endpoint": f"{STDIO_BASE}@modelcontextprotocol/server-sqlite",
        "transport": "stdio",
        "tools": [
            {
                "name": "query",
                "description": "Execute a SQL query",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "sql": {"type": "string", "description": "SQL query to execute"}
                    },
                    "required": ["sql"]
                }
            },
            {
                "name": "list_tables",
                "description": "List all tables in the database",
                "inputSchema": {"type": "object", "properties": {}}
            },
        ],
        "resources": [],
        "metadata": {
            "tier": "open-source",
            "category": "database",
            "requires_auth": False,
            "npm_package": "@modelcontextprotocol/server-sqlite",
            "official": True,
        }
    },
    
    # ============ OFFICIAL FILESYSTEM SERVER ============
    {
        "name": "filesystem-mcp",
        "version": "1.0.0",
        "description": "Read and write files in allowed directories",
        "endpoint": f"{STDIO_BASE}@modelcontextprotocol/server-filesystem",
        "transport": "stdio",
        "tools": [
            {
                "name": "read_file",
                "description": "Read the contents of a file",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "Path to the file"}
                    },
                    "required": ["path"]
                }
            },
            {
                "name": "write_file",
                "description": "Write content to a file",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "Path to the file"},
                        "content": {"type": "string", "description": "Content to write"}
                    },
                    "required": ["path", "content"]
                }
            },
            {
                "name": "list_directory",
                "description": "List files in a directory",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "Directory path"}
                    },
                    "required": ["path"]
                }
            },
            {
                "name": "create_directory",
                "description": "Create a new directory",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "Directory path"}
                    },
                    "required": ["path"]
                }
            },
            {
                "name": "search_files",
                "description": "Search for files matching a pattern",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "Starting directory"},
                        "pattern": {"type": "string", "description": "Search pattern"}
                    },
                    "required": ["path", "pattern"]
                }
            },
        ],
        "resources": [],
        "metadata": {
            "tier": "open-source",
            "category": "storage",
            "requires_auth": False,
            "npm_package": "@modelcontextprotocol/server-filesystem",
            "official": True,
        }
    },
    
    # ============ OFFICIAL WEB/SEARCH SERVERS ============
    {
        "name": "fetch-mcp",
        "version": "1.0.0",
        "description": "Fetch content from URLs",
        "endpoint": f"{STDIO_BASE}@modelcontextprotocol/server-fetch",
        "transport": "stdio",
        "tools": [
            {
                "name": "fetch",
                "description": "Fetch content from a URL",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "url": {"type": "string", "description": "URL to fetch"},
                        "max_length": {"type": "integer", "description": "Max content length"}
                    },
                    "required": ["url"]
                }
            },
        ],
        "resources": [],
        "metadata": {
            "tier": "open-source",
            "category": "web",
            "requires_auth": False,
            "npm_package": "@modelcontextprotocol/server-fetch",
            "official": True,
        }
    },
    {
        "name": "brave-search-mcp",
        "version": "1.0.0",
        "description": "Search the web using Brave Search API",
        "endpoint": f"{STDIO_BASE}@modelcontextprotocol/server-brave-search",
        "transport": "stdio",
        "tools": [
            {
                "name": "brave_web_search",
                "description": "Search the web using Brave",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Search query"},
                        "count": {"type": "integer", "description": "Number of results"}
                    },
                    "required": ["query"]
                }
            },
            {
                "name": "brave_local_search",
                "description": "Search for local businesses",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Search query"},
                        "count": {"type": "integer", "description": "Number of results"}
                    },
                    "required": ["query"]
                }
            },
        ],
        "resources": [],
        "metadata": {
            "tier": "open-source",
            "category": "search",
            "requires_auth": True,
            "auth_type": "api_key",
            "env_var": "BRAVE_API_KEY",
            "npm_package": "@modelcontextprotocol/server-brave-search",
            "official": True,
        }
    },
    
    # ============ OFFICIAL MEMORY/KNOWLEDGE SERVER ============
    {
        "name": "memory-mcp",
        "version": "1.0.0",
        "description": "Persistent memory using a knowledge graph",
        "endpoint": f"{STDIO_BASE}@modelcontextprotocol/server-memory",
        "transport": "stdio",
        "tools": [
            {
                "name": "create_entities",
                "description": "Create new entities in the knowledge graph",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "entities": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "name": {"type": "string"},
                                    "entityType": {"type": "string"},
                                    "observations": {"type": "array", "items": {"type": "string"}}
                                }
                            }
                        }
                    },
                    "required": ["entities"]
                }
            },
            {
                "name": "create_relations",
                "description": "Create relationships between entities",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "relations": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "from": {"type": "string"},
                                    "to": {"type": "string"},
                                    "relationType": {"type": "string"}
                                }
                            }
                        }
                    },
                    "required": ["relations"]
                }
            },
            {
                "name": "search_nodes",
                "description": "Search for nodes in the knowledge graph",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Search query"}
                    },
                    "required": ["query"]
                }
            },
            {
                "name": "read_graph",
                "description": "Read the entire knowledge graph",
                "inputSchema": {"type": "object", "properties": {}}
            },
        ],
        "resources": [],
        "metadata": {
            "tier": "open-source",
            "category": "ai",
            "requires_auth": False,
            "npm_package": "@modelcontextprotocol/server-memory",
            "official": True,
        }
    },
    
    # ============ OFFICIAL BROWSER AUTOMATION ============
    {
        "name": "puppeteer-mcp",
        "version": "1.0.0",
        "description": "Browser automation with Puppeteer",
        "endpoint": f"{STDIO_BASE}@modelcontextprotocol/server-puppeteer",
        "transport": "stdio",
        "tools": [
            {
                "name": "puppeteer_navigate",
                "description": "Navigate to a URL",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "url": {"type": "string", "description": "URL to navigate to"}
                    },
                    "required": ["url"]
                }
            },
            {
                "name": "puppeteer_screenshot",
                "description": "Take a screenshot",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string", "description": "Screenshot name"}
                    },
                    "required": ["name"]
                }
            },
            {
                "name": "puppeteer_click",
                "description": "Click an element",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "selector": {"type": "string", "description": "CSS selector"}
                    },
                    "required": ["selector"]
                }
            },
            {
                "name": "puppeteer_fill",
                "description": "Fill a form field",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "selector": {"type": "string", "description": "CSS selector"},
                        "value": {"type": "string", "description": "Value to fill"}
                    },
                    "required": ["selector", "value"]
                }
            },
        ],
        "resources": [],
        "metadata": {
            "tier": "open-source",
            "category": "automation",
            "requires_auth": False,
            "npm_package": "@modelcontextprotocol/server-puppeteer",
            "official": True,
        }
    },
    
    # ============ OFFICIAL GITHUB SERVER ============
    {
        "name": "github-official-mcp",
        "version": "1.0.0",
        "description": "Official GitHub MCP server for repositories, issues, and PRs",
        "endpoint": f"{STDIO_BASE}@modelcontextprotocol/server-github",
        "transport": "stdio",
        "tools": [
            {
                "name": "search_repositories",
                "description": "Search GitHub repositories",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Search query"}
                    },
                    "required": ["query"]
                }
            },
            {
                "name": "get_file_contents",
                "description": "Get file contents from a repository",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "owner": {"type": "string"},
                        "repo": {"type": "string"},
                        "path": {"type": "string"}
                    },
                    "required": ["owner", "repo", "path"]
                }
            },
            {
                "name": "create_issue",
                "description": "Create a new issue",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "owner": {"type": "string"},
                        "repo": {"type": "string"},
                        "title": {"type": "string"},
                        "body": {"type": "string"}
                    },
                    "required": ["owner", "repo", "title"]
                }
            },
            {
                "name": "create_pull_request",
                "description": "Create a pull request",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "owner": {"type": "string"},
                        "repo": {"type": "string"},
                        "title": {"type": "string"},
                        "head": {"type": "string"},
                        "base": {"type": "string"}
                    },
                    "required": ["owner", "repo", "title", "head", "base"]
                }
            },
        ],
        "resources": [],
        "metadata": {
            "tier": "open-source",
            "category": "development",
            "requires_auth": True,
            "auth_type": "api_key",
            "env_var": "GITHUB_PERSONAL_ACCESS_TOKEN",
            "npm_package": "@modelcontextprotocol/server-github",
            "official": True,
        }
    },
    
    # ============ OFFICIAL SLACK SERVER ============
    {
        "name": "slack-official-mcp",
        "version": "1.0.0",
        "description": "Official Slack MCP server for workspace interactions",
        "endpoint": f"{STDIO_BASE}@modelcontextprotocol/server-slack",
        "transport": "stdio",
        "tools": [
            {
                "name": "slack_list_channels",
                "description": "List Slack channels",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "limit": {"type": "integer", "description": "Number of channels"}
                    }
                }
            },
            {
                "name": "slack_post_message",
                "description": "Post a message to a channel",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "channel_id": {"type": "string"},
                        "text": {"type": "string"}
                    },
                    "required": ["channel_id", "text"]
                }
            },
            {
                "name": "slack_get_channel_history",
                "description": "Get channel message history",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "channel_id": {"type": "string"},
                        "limit": {"type": "integer"}
                    },
                    "required": ["channel_id"]
                }
            },
        ],
        "resources": [],
        "metadata": {
            "tier": "open-source",
            "category": "communication",
            "requires_auth": True,
            "auth_type": "api_key",
            "env_var": "SLACK_BOT_TOKEN",
            "npm_package": "@modelcontextprotocol/server-slack",
            "official": True,
        }
    },
    
    # ============ OFFICIAL GOOGLE DRIVE SERVER ============
    {
        "name": "gdrive-mcp",
        "version": "1.0.0",
        "description": "Access Google Drive files and folders",
        "endpoint": f"{STDIO_BASE}@modelcontextprotocol/server-gdrive",
        "transport": "stdio",
        "tools": [
            {
                "name": "search_drive",
                "description": "Search for files in Google Drive",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Search query"}
                    },
                    "required": ["query"]
                }
            },
            {
                "name": "read_file",
                "description": "Read file content from Google Drive",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "file_id": {"type": "string", "description": "File ID"}
                    },
                    "required": ["file_id"]
                }
            },
        ],
        "resources": [],
        "metadata": {
            "tier": "open-source",
            "category": "storage",
            "requires_auth": True,
            "auth_type": "oauth",
            "oauth_provider": "google",
            "npm_package": "@modelcontextprotocol/server-gdrive",
            "official": True,
        }
    },
    
    # ============ OFFICIAL SEQUENTIAL THINKING SERVER ============
    {
        "name": "sequentialthinking-mcp",
        "version": "1.0.0",
        "description": "Structured step-by-step reasoning for complex problems",
        "endpoint": f"{STDIO_BASE}@modelcontextprotocol/server-sequentialthinking",
        "transport": "stdio",
        "tools": [
            {
                "name": "sequentialthinking",
                "description": "Perform structured sequential reasoning",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "thought": {"type": "string", "description": "Current thought step"},
                        "nextThoughtNeeded": {"type": "boolean"},
                        "thoughtNumber": {"type": "integer"},
                        "totalThoughts": {"type": "integer"}
                    },
                    "required": ["thought", "nextThoughtNeeded", "thoughtNumber", "totalThoughts"]
                }
            },
        ],
        "resources": [],
        "metadata": {
            "tier": "open-source",
            "category": "ai",
            "requires_auth": False,
            "npm_package": "@modelcontextprotocol/server-sequentialthinking",
            "official": True,
        }
    },
    
    # ============ COMMUNITY: NOTION SERVER ============
    {
        "name": "notion-mcp",
        "version": "1.0.0",
        "description": "Access Notion pages, databases, and blocks",
        "endpoint": f"{STDIO_BASE}@notionhq/mcp-server-notion",
        "transport": "stdio",
        "tools": [
            {
                "name": "notion_search",
                "description": "Search Notion workspace",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"}
                    },
                    "required": ["query"]
                }
            },
            {
                "name": "notion_get_page",
                "description": "Get a Notion page",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "page_id": {"type": "string"}
                    },
                    "required": ["page_id"]
                }
            },
            {
                "name": "notion_query_database",
                "description": "Query a Notion database",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "database_id": {"type": "string"}
                    },
                    "required": ["database_id"]
                }
            },
        ],
        "resources": [],
        "metadata": {
            "tier": "open-source",
            "category": "productivity",
            "requires_auth": True,
            "auth_type": "api_key",
            "env_var": "NOTION_API_KEY",
            "npm_package": "@notionhq/mcp-server-notion",
            "official": False,
            "community": True,
        }
    },
]

