# MCP Server Development Guide

## Overview

MCP (Model Context Protocol) servers provide tool integrations for the Intellibooks AI system. Each server exposes tools that agents can call to interact with external services.

**Key Architecture:**
- All MCP servers are **Python-based** using FastAPI
- OAuth is handled **centrally via Nango** - admin sets up once, users just authenticate
- Servers use **HTTP transport** and expose a `/mcp` endpoint
- All servers are in `services/mcp-servers/src/`

## Transport Types Explained

MCP supports multiple transport protocols. We use **HTTP** for our servers:

| Transport | Protocol | Description | When to Use |
|-----------|----------|-------------|-------------|
| **HTTP** ✅ | JSON-RPC over HTTP POST | Simple request/response model | **Our choice** - Best for tool calls, stateless, easy to deploy |
| **SSE** | Server-Sent Events | Server pushes events to client | Streaming LLM responses, real-time notifications |
| **stdio** | Standard I/O | Pipes stdin/stdout | Local CLI tools (Claude Desktop plugins) |
| **WebSocket** | Bidirectional WS | Full-duplex communication | Real-time bidirectional needs |

### Why We Use HTTP (Not SSE)

1. **Simplicity**: Each tool call is a single request → response
2. **Stateless**: No connection management, easy to scale
3. **Reliability**: Works with any HTTP client, load balancers, proxies
4. **Sufficient**: Tool calls like "list tasks" or "get emails" don't need streaming

### When You'd Use SSE Instead

SSE is only needed if:
- You need to **stream** long responses token-by-token (like LLM output)
- You need server-initiated **push notifications**

For Intellibooks MCP servers, HTTP is the correct choice.

### Our HTTP Implementation

```python
# base.py - How our HTTP transport works
@self.app.post("/mcp")
async def handle_mcp(request: Request):
    body = await request.json()

    # JSON-RPC 2.0 methods
    if method == "tools/list":
        return {"tools": self.tools}
    elif method == "tools/call":
        result = await self.handle_tool(name, arguments)
        return {"content": [{"type": "text", "text": json.dumps(result)}]}
```

## How Nango OAuth Works (For End Users)

1. **Admin Setup (You):** Configure OAuth apps in Nango dashboard with your credentials
2. **User Authentication:** Users click "Connect" → redirected to OAuth flow (e.g., Google login)
3. **Nango Stores Tokens:** Nango securely stores and refreshes tokens
4. **MCP Servers Use Tokens:** When a tool is called with `user_id`, we fetch their token from Nango

**Users never need to provide client_id/client_secret!**

## Quick Start

### Option 1: Using Base Class (Recommended)

```python
"""Your Service MCP Server - Access YourService via Nango OAuth."""

import logging
import os
from typing import Any

import httpx

from .base import BaseMCPServer, create_tool_schema
from .nango_client import get_connection_credentials

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

API_BASE = "https://api.yourservice.com/v1"


class YourServiceMCPServer(BaseMCPServer):
    """MCP Server for YourService operations."""

    name = "yourservice-mcp"
    description = "YourService integration MCP server"
    version = "1.0.0"

    @property
    def tools(self) -> list[dict[str, Any]]:
        return [
            create_tool_schema(
                name="list_items",
                description="List items from YourService",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "max_results": {"type": "integer", "default": 10},
                },
                required=["user_id"],
            ),
            create_tool_schema(
                name="get_item",
                description="Get a specific item",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "item_id": {"type": "string", "description": "The item ID"},
                },
                required=["user_id", "item_id"],
            ),
        ]

    async def handle_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Route tool calls to handlers."""
        handlers = {
            "list_items": self._list_items,
            "get_item": self._get_item,
        }
        handler = handlers.get(tool_name)
        if handler:
            return await handler(**arguments)
        return {"error": f"Unknown tool: {tool_name}"}

    async def _get_token(self, user_id: str) -> str | None:
        """Get access token for user via Nango."""
        credentials = await get_connection_credentials("yourservice", user_id)
        if not credentials:
            return None
        return credentials.get("access_token")

    async def _list_items(self, user_id: str, max_results: int = 10) -> dict[str, Any]:
        """List items."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No connection found for user"}

            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{API_BASE}/items",
                    headers={"Authorization": f"Bearer {token}"},
                    params={"limit": max_results},
                )
                response.raise_for_status()
                return response.json()
        except Exception as e:
            logger.exception(f"Error: {e}")
            return {"error": str(e)}

    async def _get_item(self, user_id: str, item_id: str) -> dict[str, Any]:
        """Get specific item."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No connection found for user"}

            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{API_BASE}/items/{item_id}",
                    headers={"Authorization": f"Bearer {token}"},
                )
                response.raise_for_status()
                return response.json()
        except Exception as e:
            logger.exception(f"Error: {e}")
            return {"error": str(e)}


# Create server instance
server = YourServiceMCPServer()
app = server.app

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("YOURSERVICE_MCP_PORT", "8025"))
    uvicorn.run(app, host="0.0.0.0", port=port)
```

## Existing Servers

| Server | Port | Provider Key | Description |
|--------|------|--------------|-------------|
| gmail-mcp | 8014 | google-mail | Gmail via Google OAuth |
| zoho-mail-mcp | 8021 | zoho-mail | Zoho Mail |
| slack-mcp | 8012 | slack | Slack channels, messages |
| teams-mcp | 8013 | microsoft-teams | MS Teams |
| github-mcp | 8011 | github | GitHub repos, issues, PRs |
| drive-mcp | 8015 | google-drive | Google Drive files |
| clickup-mcp | 8016 | clickup | ClickUp tasks |
| jira-mcp | 8023 | jira | Jira issues, projects |
| notion-mcp | 8024 | notion | Notion pages, databases |
| azure-devops-mcp | 8017 | azure-devops | Azure DevOps work items |
| zoom-mcp | 8018 | zoom | Zoom meetings |
| neo4j-mcp | 8019 | - | Neo4j graph (no OAuth) |
| chromadb-mcp | 8020 | - | ChromaDB vectors (no OAuth) |
| database-mcp | 8010 | - | Database queries (no OAuth) |

## Port Assignment

Pick the next available port starting from 8025:

| Port Range | Category |
|------------|----------|
| 8010-8013 | Core/Communication |
| 8014-8021 | Email/Productivity |
| 8023-8030 | Project Management |
| 8031+ | New servers |

## OAuth Integration (via Nango)

### 1. Set Up Provider in Nango Dashboard

1. Go to your Nango dashboard
2. Add a new integration (e.g., "yourservice")
3. Configure OAuth credentials (client_id, client_secret, scopes)
4. Note the **provider config key** (e.g., "yourservice")

### 2. Use in Your Server

```python
from .nango_client import get_connection_credentials

async def _get_token(self, user_id: str) -> str | None:
    credentials = await get_connection_credentials("yourservice", user_id)
    if not credentials:
        return None
    return credentials.get("access_token")
```

### Provider Keys Must Match Nango

| Service | Nango Provider Key |
|---------|-------------------|
| Gmail | google-mail |
| Google Drive | google-drive |
| Slack | slack |
| MS Teams | microsoft-teams |
| GitHub | github |
| Jira | jira |
| Notion | notion |
| ClickUp | clickup |
| Zoom | zoom |
| Azure DevOps | azure-devops |
| Zoho Mail | zoho-mail |

## Registration in Gateway

Add your server to `services/mcp-gateway/src/registry.py`:

```python
{
    "name": "yourservice-mcp",
    "version": "1.0.0",
    "description": "YourService integration MCP server via Nango OAuth",
    "endpoint": os.getenv("YOURSERVICE_MCP_URL", "http://localhost:8025"),
    "transport": "http",
    "tools": [
        {"name": "list_items", "description": "List items from YourService"},
        {"name": "get_item", "description": "Get item details"},
    ],
    "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "yourservice"},
},
```

## Running Your Server

```bash
# From project root
python -m uvicorn services.mcp-servers.src.yourservice_server:app --host 0.0.0.0 --port 8025

# Or using the run script
node scripts/run-python-service.js yourservice-mcp
```

## Testing

```bash
# List tools
curl -X POST http://localhost:8025/mcp \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc": "2.0", "id": "1", "method": "tools/list", "params": {}}'

# Call a tool
curl -X POST http://localhost:8025/mcp \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0",
    "id": "2",
    "method": "tools/call",
    "params": {
      "name": "list_items",
      "arguments": {"user_id": "user_abc123", "max_results": 5}
    }
  }'
```

## Checklist for New MCP Server

- [ ] Create `yourservice_server.py` extending `BaseMCPServer`
- [ ] Define tools using `create_tool_schema()`
- [ ] Implement `handle_tool()` method
- [ ] Use `get_connection_credentials()` for OAuth
- [ ] Add port to `.env.example`
- [ ] Register in `registry.py`
- [ ] Test with curl
- [ ] Add to Daily Briefing if applicable (in context-aggregator)

## Files to Submit

When contributing a new server:

1. `services/mcp-servers/src/yourservice_server.py`
2. Registry entry for `services/mcp-gateway/src/registry.py`
3. Port number to add to `.env.example`
4. Any new pip dependencies for `requirements.txt`

## File Structure

```
services/mcp-servers/
├── src/
│   ├── __init__.py
│   ├── base.py              # BaseMCPServer class
│   ├── nango_client.py      # OAuth token fetching
│   ├── gmail_server.py      # Gmail MCP
│   ├── slack_server.py      # Slack MCP
│   ├── teams_server.py      # MS Teams MCP
│   ├── github_server.py     # GitHub MCP
│   ├── drive_server.py      # Google Drive MCP
│   ├── clickup_server.py    # ClickUp MCP
│   ├── jira_server.py       # Jira MCP
│   ├── notion_server.py     # Notion MCP
│   ├── azure_devops_server.py  # Azure DevOps MCP
│   ├── zoom_server.py       # Zoom MCP
│   └── zoho_mail_server.py  # Zoho Mail MCP
├── .env                     # Your Nango secret key
├── .env.example             # Template
├── requirements.txt         # Python dependencies
└── MCP_SERVER_GUIDE.md      # This file
```
