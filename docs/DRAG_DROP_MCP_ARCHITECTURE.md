# Drag-and-Drop MCP Connection Architecture

This document describes the architecture for enabling users to connect any MCP server through a drag-and-drop interface.

## System Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                      Frontend (React/Next.js)                   │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │              MCPConnectionManager Component              │   │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐   │   │
│  │  │ Server Cards │  │  Drop Zone   │  │ Tool Palette │   │   │
│  │  │ (Draggable)  │  │  (Droppable) │  │  (Selected)  │   │   │
│  │  └──────────────┘  └──────────────┘  └──────────────┘   │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              │                                  │
│                              ▼                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                     API Layer                            │   │
│  │  • GET /api/mcp/available-servers                        │   │
│  │  • POST /api/mcp/connections                             │   │
│  │  • DELETE /api/mcp/connections/{server}                  │   │
│  │  • POST /api/mcp/custom-servers                          │   │
│  └─────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      MCP Gateway Service                        │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                  Connection Manager                      │   │
│  │  • User connection storage (PostgreSQL)                  │   │
│  │  • OAuth token management (Nango)                        │   │
│  │  • Custom server registration                            │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              │                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                     MCP Registry                         │   │
│  │  • Built-in servers (Gmail, Slack, GitHub, etc.)         │   │
│  │  • Custom user servers                                   │   │
│  │  • Tool discovery & schema management                    │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              │                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                     MCP Router                           │   │
│  │  • User-isolated routing                                 │   │
│  │  • Connection validation                                 │   │
│  │  • Tool execution                                        │   │
│  └─────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                       MCP Servers                               │
│  ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌────────────┐   │
│  │ Gmail MCP  │ │ Slack MCP  │ │ GitHub MCP │ │ Custom MCP │   │
│  │ (Built-in) │ │ (Built-in) │ │ (Built-in) │ │ (User)     │   │
│  └────────────┘ └────────────┘ └────────────┘ └────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

## Database Schema

### User Connections Table
```sql
CREATE TABLE mcp_user_connections (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id VARCHAR(255) NOT NULL,              -- Clerk user ID
    workspace_id VARCHAR(255),                   -- Optional workspace
    server_name VARCHAR(100) NOT NULL,           -- e.g., 'gmail-mcp'
    provider_key VARCHAR(100) NOT NULL,          -- Nango provider key
    nango_connection_id VARCHAR(255),            -- Nango connection reference
    status VARCHAR(50) DEFAULT 'connected',      -- connected, disconnected, error
    enabled_tools TEXT[],                        -- Whitelist of enabled tools
    settings JSONB DEFAULT '{}',                 -- User preferences
    last_used_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(user_id, server_name, workspace_id)
);
```

### Custom MCP Servers Table
```sql
CREATE TABLE mcp_custom_servers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id VARCHAR(255) NOT NULL,              -- User who created this
    workspace_id VARCHAR(255),                   -- Workspace scope
    name VARCHAR(100) NOT NULL,
    display_name VARCHAR(255) NOT NULL,
    description TEXT,
    transport VARCHAR(50) NOT NULL,              -- http, stdio, sse, websocket
    endpoint VARCHAR(500),                       -- URL for HTTP transport
    command VARCHAR(500),                        -- Command for stdio transport
    args TEXT[],                                 -- Arguments for stdio
    env_vars JSONB,                              -- Environment variables
    auth_type VARCHAR(50) DEFAULT 'none',        -- none, api_key, oauth2
    oauth_provider VARCHAR(100),                 -- Nango provider key
    tools JSONB DEFAULT '[]',                    -- Tool definitions
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(owner_id, name, workspace_id)
);
```

## API Endpoints

### List Available Servers
```http
GET /api/mcp/available-servers?user_id={user_id}&workspace_id={workspace_id}
```

**Response:**
```json
{
  "tier1": [
    {
      "name": "gmail-mcp",
      "description": "Gmail integration",
      "tools_count": 6,
      "requires_auth": true,
      "oauth_provider": "google-mail",
      "is_connected": true,
      "connection": {
        "id": "uuid",
        "status": "connected"
      }
    }
  ],
  "tier2": [...],
  "demo": [...],
  "total": 35
}
```

### Connect to Server
```http
POST /api/mcp/connections?user_id={user_id}
Content-Type: application/json

{
  "server_name": "gmail-mcp",
  "provider_key": "google-mail",
  "nango_connection_id": "conn_abc123"
}
```

### Disconnect from Server
```http
DELETE /api/mcp/connections/{server_name}?user_id={user_id}
```

### Add Custom Server
```http
POST /api/mcp/custom-servers?user_id={user_id}
Content-Type: application/json

{
  "name": "my-custom-mcp",
  "display_name": "My Custom MCP",
  "transport": "http",
  "endpoint": "https://my-server.com/mcp",
  "auth_type": "api_key",
  "description": "My custom integration"
}
```

## Frontend Component

### MCPConnectionManager.tsx

The main UI component provides:

1. **Server Cards** - Display available MCP servers with connection status
2. **Drag-and-Drop** - Tools can be dragged to agent builder
3. **OAuth Flow** - Integrated with Nango for seamless authentication
4. **Tool Filtering** - Enable/disable specific tools per server

```tsx
import { DndContext, DragEndEvent } from "@dnd-kit/core";

export default function MCPConnectionManager({ onToolsChange }) {
  // Fetch available servers
  const { data: servers } = useQuery({
    queryKey: ["mcp", "available-servers", userId],
    queryFn: () => fetchAvailableServers(userId),
  });

  // Handle OAuth connection
  const handleConnect = (server: MCPServer) => {
    // Open Nango OAuth popup
    window.open(
      `https://api.nango.dev/oauth/connect/${server.oauth_provider}?user_id=${userId}`,
      "nango-oauth"
    );
  };

  // Handle drag-and-drop
  const handleDragEnd = (event: DragEndEvent) => {
    if (event.over?.id === "agent-tools-drop-zone") {
      const tool = event.active.data.current?.tool;
      onToolsChange([...selectedTools, tool]);
    }
  };

  return (
    <DndContext onDragEnd={handleDragEnd}>
      <DropZone id="agent-tools-drop-zone" />
      <ServerList servers={servers} onConnect={handleConnect} />
    </DndContext>
  );
}
```

## User Isolation Implementation

### Five-Layer Authentication Model

```
Layer 1: Agent Identity
├── Who is making the request?
├── API key / session token validation
│
Layer 2: User Authentication  
├── Which user owns this agent?
├── Clerk user ID verification
│
Layer 3: Consent & Authorization
├── Has user authorized this server?
├── Check mcp_user_connections table
│
Layer 4: MCP Server Access
├── Does connection exist in Nango?
├── Validate nango_connection_id
│
Layer 5: Upstream Service Access
├── Use user's OAuth tokens
├── Only access that user's data
```

### Connection Validation Flow

```python
async def validate_user_connection(user_id: str, server_name: str, connection_id: str):
    """
    Validate that a connection belongs to the requesting user.
    
    SECURITY: This prevents user A from accessing user B's data.
    """
    # 1. Check our database for user's connection
    connection = await connection_manager.get_connection(user_id, server_name)
    if not connection:
        raise HTTPException(401, "No connection found for this user")
    
    # 2. If connection_id provided, validate it matches
    if connection_id and connection["nango_connection_id"] != connection_id:
        logger.warning(f"🔒 [Security] Connection ID mismatch for user {user_id}")
        raise HTTPException(403, "Connection ID does not match")
    
    # 3. Fetch and validate from Nango
    credentials = await get_connection_credentials(
        provider=connection["provider_key"],
        user_id=user_id,
        connection_id=connection["nango_connection_id"]
    )
    
    if not credentials:
        # Update status to disconnected
        await connection_manager.update_connection_status(
            user_id, server_name, "disconnected", "Token expired or revoked"
        )
        raise HTTPException(401, "Connection expired. Please reconnect.")
    
    return connection
```

### Passing Connection Context

Every MCP tool call includes connection context in the `_meta` field:

```python
# In MCP Router
async def execute_tool(user_id: str, server_name: str, tool_name: str, arguments: dict):
    # Get user's specific connection
    connection = await validate_user_connection(user_id, server_name)
    
    # Inject connection context for isolation
    arguments["_meta"] = {
        "connection_id": connection["nango_connection_id"],
        "user_id": user_id,
    }
    
    # Execute tool with isolated credentials
    return await mcp_server.call_tool(tool_name, arguments)
```

## Custom MCP Server Registration

### HTTP Transport

```json
{
  "name": "custom-api",
  "transport": "http",
  "endpoint": "https://api.example.com/mcp",
  "auth_type": "api_key",
  "api_key_header": "X-API-Key"
}
```

### stdio Transport (Local Process)

```json
{
  "name": "local-filesystem",
  "transport": "stdio",
  "command": "npx",
  "args": ["@modelcontextprotocol/server-filesystem", "/allowed/path"]
}
```

### Tool Discovery

When a custom server is registered, the gateway automatically discovers its tools:

```python
async def discover_tools(server: CustomServer) -> list[dict]:
    """Discover tools from a custom MCP server."""
    if server.transport == "http":
        response = await httpx.post(
            f"{server.endpoint}",
            json={"jsonrpc": "2.0", "method": "tools/list", "id": "1"}
        )
        return response.json().get("result", {}).get("tools", [])
    
    elif server.transport == "stdio":
        process = await start_stdio_process(server)
        # Send tools/list request via stdin
        # Parse response from stdout
        return discovered_tools
```

## Security Considerations

### 1. User Data Isolation
- Each user's connections are stored separately
- Connection IDs are validated on every request
- Cross-user access attempts are logged and blocked

### 2. OAuth Token Management
- Tokens stored securely in Nango
- Automatic refresh handling
- Revocation support

### 3. Custom Server Security
- Sandbox custom stdio processes
- Rate limiting on API endpoints
- Input validation for all tool arguments

### 4. Audit Logging
```python
# Log all MCP operations for security audit
logger.info(
    f"🔒 MCP Operation: user={user_id} server={server_name} "
    f"tool={tool_name} connection={connection_id}"
)
```

## Implementation Files

- **Database Schema**: `infrastructure/docker/init-scripts/15_mcp_connections_tables.sql`
- **Connection Manager**: `services/mcp_gateway/src/connections.py`
- **API Endpoints**: `services/mcp_gateway/src/main.py`
- **UI Component**: `apps/ui/app/components/studio/MCPConnectionManager.tsx`
- **MCP Servers**: `services/mcp_servers/src/` (gmail, slack, github, zoom, zoho-mail, clickup)

