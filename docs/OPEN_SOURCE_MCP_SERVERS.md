# Open-Source MCP Servers Reference

This document lists production-ready, battle-tested open-source MCP servers that can be integrated into your system.

## Official Anthropic MCP Servers

These servers are maintained by Anthropic and are considered production-quality.

### 1. Filesystem MCP Server
**Repository**: https://github.com/modelcontextprotocol/servers/tree/main/src/filesystem

```bash
npx @modelcontextprotocol/server-filesystem /path/to/allowed/directory
```

**Tools**: `read_file`, `write_file`, `list_directory`, `create_directory`, `search_files`, `get_file_info`, `move_file`

---

### 2. PostgreSQL MCP Server
**Repository**: https://github.com/modelcontextprotocol/servers/tree/main/src/postgres

```bash
npx @modelcontextprotocol/server-postgres "postgresql://user:pass@localhost/db"
```

**Tools**: `query` (read-only SQL), `list_tables`, `describe_table`

---

### 3. SQLite MCP Server
**Repository**: https://github.com/modelcontextprotocol/servers/tree/main/src/sqlite

```bash
npx @modelcontextprotocol/server-sqlite /path/to/database.db
```

**Tools**: `query`, `list_tables`, `describe_table`

---

### 4. Google Drive MCP Server
**Repository**: https://github.com/modelcontextprotocol/servers/tree/main/src/gdrive

```bash
npx @modelcontextprotocol/server-gdrive
```

**Tools**: `search_files`, `read_file`, `list_files`

---

### 5. Google Maps MCP Server
**Repository**: https://github.com/modelcontextprotocol/servers/tree/main/src/google-maps

```bash
GOOGLE_MAPS_API_KEY=... npx @modelcontextprotocol/server-google-maps
```

**Tools**: `geocode`, `reverse_geocode`, `search_places`, `get_place_details`, `get_directions`, `distance_matrix`

---

### 6. GitHub MCP Server
**Repository**: https://github.com/modelcontextprotocol/servers/tree/main/src/github

```bash
GITHUB_PERSONAL_ACCESS_TOKEN=... npx @modelcontextprotocol/server-github
```

**Tools**: `create_or_update_file`, `search_repositories`, `create_repository`, `get_file_contents`, `push_files`, `create_issue`, `create_pull_request`, `fork_repository`, `create_branch`, `list_commits`, `list_issues`, `update_issue`, `add_issue_comment`, `search_code`, `search_issues`, `search_users`, `get_issue`, `get_pull_request`, `list_pull_requests`, `create_pull_request_review`, `merge_pull_request`, `get_pull_request_files`, `get_pull_request_status`, `update_pull_request_branch`, `get_pull_request_comments`, `get_pull_request_reviews`

---

### 7. Slack MCP Server
**Repository**: https://github.com/modelcontextprotocol/servers/tree/main/src/slack

```bash
SLACK_BOT_TOKEN=... SLACK_TEAM_ID=... npx @modelcontextprotocol/server-slack
```

**Tools**: `list_channels`, `post_message`, `reply_to_thread`, `add_reaction`, `get_channel_history`, `get_thread_replies`, `get_users`, `get_user_profile`

---

### 8. Brave Search MCP Server
**Repository**: https://github.com/modelcontextprotocol/servers/tree/main/src/brave-search

```bash
BRAVE_API_KEY=... npx @modelcontextprotocol/server-brave-search
```

**Tools**: `web_search`, `local_search`

---

### 9. Fetch (Web) MCP Server
**Repository**: https://github.com/modelcontextprotocol/servers/tree/main/src/fetch

```bash
npx @modelcontextprotocol/server-fetch
```

**Tools**: `fetch` (HTTP requests)

---

### 10. Memory MCP Server
**Repository**: https://github.com/modelcontextprotocol/servers/tree/main/src/memory

```bash
npx @modelcontextprotocol/server-memory
```

**Tools**: `create_entities`, `create_relations`, `add_observations`, `delete_entities`, `delete_observations`, `delete_relations`, `read_graph`, `search_nodes`, `open_nodes`

---

### 11. Puppeteer MCP Server
**Repository**: https://github.com/modelcontextprotocol/servers/tree/main/src/puppeteer

```bash
npx @modelcontextprotocol/server-puppeteer
```

**Tools**: `navigate`, `screenshot`, `click`, `fill`, `select`, `hover`, `evaluate`

---

### 12. Sentry MCP Server
**Repository**: https://github.com/modelcontextprotocol/servers/tree/main/src/sentry

```bash
SENTRY_AUTH_TOKEN=... SENTRY_ORG=... npx @modelcontextprotocol/server-sentry
```

**Tools**: `list_issues`, `get_issue_details`, `list_projects`

---

### 13. Sequential Thinking MCP Server
**Repository**: https://github.com/modelcontextprotocol/servers/tree/main/src/sequentialthinking

```bash
npx @modelcontextprotocol/server-sequentialthinking
```

**Tools**: `sequentialthinking` (guided reasoning)

---

## Community MCP Servers

### Notion MCP Server
**Repository**: https://github.com/modelcontextprotocol/servers/tree/main/src/notion

```bash
NOTION_API_TOKEN=... npx @notionhq/mcp-server-notion
```

**Tools**: Notion database and page operations

---

### Todoist MCP Server
**Repository**: https://github.com/abhiz123/todoist-mcp-server

```bash
npm install -g todoist-mcp-server
```

**Tools**: Task and project management

---

### AWS KB Retrieval MCP Server
**Repository**: https://github.com/modelcontextprotocol/servers/tree/main/src/aws-kb-retrieval-server

**Tools**: AWS Knowledge Base retrieval operations

---

### EverArt MCP Server
**Repository**: https://github.com/modelcontextprotocol/servers/tree/main/src/everart

**Tools**: AI image generation

---

### GitLab MCP Server
**Repository**: https://github.com/modelcontextprotocol/servers/tree/main/src/gitlab

**Tools**: GitLab repository operations

---

## Integration Pattern

### Using Official MCP Servers

To integrate an official MCP server into your gateway:

```python
# services/mcp_gateway/src/registry.py

OPEN_SOURCE_SERVERS = [
    {
        "name": "postgres-mcp",
        "transport": "stdio",
        "command": "npx",
        "args": ["@modelcontextprotocol/server-postgres", DATABASE_URL],
        "requires_auth": False,
        "tier": 1,
    },
    {
        "name": "filesystem-mcp", 
        "transport": "stdio",
        "command": "npx",
        "args": ["@modelcontextprotocol/server-filesystem", "/allowed/path"],
        "requires_auth": False,
        "tier": 1,
    },
    {
        "name": "github-official-mcp",
        "transport": "stdio",
        "command": "npx",
        "args": ["@modelcontextprotocol/server-github"],
        "env": {"GITHUB_PERSONAL_ACCESS_TOKEN": "{{user.github_token}}"},
        "requires_auth": True,
        "oauth_provider": "github",
        "tier": 1,
    },
]
```

### User Isolation with Open-Source MCPs

When using open-source MCPs that require authentication, ensure user isolation by:

1. **Per-User Token Injection**: Inject user-specific tokens at runtime
2. **Connection Scoping**: Map each user to their own Nango connection
3. **Request Validation**: Always validate user_id matches the connection owner

```python
async def create_user_mcp_process(user_id: str, server_config: dict) -> Process:
    """Spawn user-isolated MCP server process."""
    # Get user's credentials from Nango
    credentials = await get_connection_credentials(
        provider=server_config.get("oauth_provider"),
        user_id=user_id
    )
    
    # Inject credentials into environment
    env = {**os.environ, **server_config.get("env", {})}
    for key, value in env.items():
        if "{{user." in value:
            # Replace user token placeholders
            token_key = value.replace("{{user.", "").replace("}}", "")
            env[key] = credentials.get(token_key, "")
    
    # Spawn isolated process
    process = await asyncio.create_subprocess_exec(
        server_config["command"],
        *server_config.get("args", []),
        env=env,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
    )
    
    return process
```

## Recommended Setup for Production

### Tier 1 - Core Integrations (Use Custom Implementations)
These require deep integration with user context and business logic:
- **gmail-mcp** - Custom (needs user isolation, pagination)
- **slack-mcp** - Custom (needs real-time, user context)
- **github-mcp** - Custom (needs org/repo scoping)
- **zoom-mcp** - Custom (needs meeting context)
- **zoho-mail-mcp** - Custom (needs folder discovery)
- **clickup-mcp** - Custom (needs workspace context)

### Tier 2 - Use Official MCP Servers
These work well out-of-the-box:
- **postgres-mcp** - Official (read-only queries)
- **filesystem-mcp** - Official (sandboxed access)
- **brave-search-mcp** - Official (web search)
- **fetch-mcp** - Official (HTTP requests)
- **memory-mcp** - Official (knowledge graph)

### Tier 3 - Community Servers (Evaluate Carefully)
- Notion, Todoist, GitLab - Test thoroughly before production

## Resources

- **MCP Specification**: https://spec.modelcontextprotocol.io
- **Official Servers Repo**: https://github.com/modelcontextprotocol/servers
- **MCP SDK (Python)**: https://github.com/modelcontextprotocol/python-sdk
- **MCP SDK (TypeScript)**: https://github.com/modelcontextprotocol/typescript-sdk
