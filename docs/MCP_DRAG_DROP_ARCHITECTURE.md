# MCP Drag-and-Drop Integration Architecture

## 🎯 Goal

Allow users to connect ANY MCP server (their own or from a marketplace) with a simple drag-and-drop interface, without requiring code changes.

## 🏗️ Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        Frontend UI                               │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │
│  │ MCP Browser │  │ My MCPs     │  │ Marketplace │              │
│  │ (Available) │  │ (Connected) │  │ (Discover)  │              │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘              │
│         │                │                │                      │
│         └────────────────┼────────────────┘                      │
│                          ▼                                       │
│              ┌───────────────────────┐                          │
│              │   MCP Connection UI   │                          │
│              │   - Drag & Drop       │                          │
│              │   - OAuth Flow        │                          │
│              │   - Config Editor     │                          │
│              └───────────┬───────────┘                          │
└──────────────────────────┼──────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                    MCP Gateway Service                           │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │                   Dynamic Registry                       │    │
│  │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐    │    │
│  │  │ Tier 1  │  │ Tier 2  │  │ User    │  │ Custom  │    │    │
│  │  │ Servers │  │ Servers │  │ Servers │  │ MCPs    │    │    │
│  │  └─────────┘  └─────────┘  └─────────┘  └─────────┘    │    │
│  └─────────────────────────────────────────────────────────┘    │
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │              User Connection Manager                     │    │
│  │  user_id → [connection_1, connection_2, ...]            │    │
│  │  Per-user OAuth credentials & MCP configs               │    │
│  └─────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                    MCP Servers Layer                             │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐        │
│  │ Built-in │  │ User's   │  │ 3rd Party│  │ Custom   │        │
│  │ Servers  │  │ Own MCP  │  │ Hosted   │  │ stdio    │        │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘        │
└─────────────────────────────────────────────────────────────────┘
```

## 📦 Data Models

### 1. MCP Server Definition (User-Provided)

```typescript
interface UserMCPServer {
  id: string;                    // Unique identifier
  name: string;                  // Display name
  description: string;           // What this MCP does
  
  // Connection method (pick one)
  connection: {
    type: "http" | "stdio" | "sse" | "websocket";
    
    // For HTTP transport
    endpoint?: string;           // e.g., "https://my-mcp.example.com"
    
    // For stdio transport
    command?: string;            // e.g., "npx @my-org/my-mcp-server"
    args?: string[];             // Command arguments
    env?: Record<string, string>; // Environment variables
  };
  
  // Authentication (optional)
  auth?: {
    type: "none" | "api_key" | "oauth2" | "bearer";
    oauth_provider?: string;     // Nango provider key
    api_key_header?: string;     // Header name for API key
  };
  
  // Tool definitions (auto-discovered or manually provided)
  tools?: MCPTool[];
  
  // User/workspace ownership
  owner_id: string;              // User who added this
  workspace_id?: string;         // Workspace scope (multi-tenant)
  
  // Metadata
  created_at: string;
  updated_at: string;
  is_active: boolean;
}
```

### 2. User MCP Connection

```typescript
interface UserMCPConnection {
  id: string;
  user_id: string;
  server_id: string;             // Reference to MCP server
  
  // Connection status
  status: "connected" | "disconnected" | "error";
  last_used: string;
  
  // Per-user credentials (stored securely)
  credentials?: {
    connection_id?: string;       // Nango connection ID
    api_key?: string;             // Encrypted API key
  };
  
  // User preferences
  enabled_tools: string[];        // Which tools to expose to agents
  permissions: {
    allow_write: boolean;
    allow_delete: boolean;
    require_approval: boolean;    // HIL for sensitive operations
  };
}
```

## 🔄 User Flow

### Flow 1: Connect a Built-in MCP (e.g., Gmail)

```
1. User opens "Integrations" panel
2. Sees list of available MCPs (Gmail, Slack, GitHub, etc.)
3. Clicks "Connect" on Gmail
4. OAuth popup opens (via Nango)
5. User authorizes
6. Connection saved with user_id isolation
7. Gmail tools appear in agent builder
```

### Flow 2: Add Custom MCP Server

```
1. User opens "Add Custom MCP" modal
2. Enters server details:
   - Name: "My Company CRM"
   - URL: "https://crm-mcp.mycompany.com"
   - Auth: API Key
3. System validates connection
4. Auto-discovers available tools
5. User selects which tools to enable
6. MCP registered for this user only
```

### Flow 3: Import from MCP Marketplace

```
1. User browses MCP marketplace
2. Finds "Airtable MCP" by community
3. Clicks "Add to My MCPs"
4. System imports server definition
5. User configures authentication
6. MCP available for user's agents
```

## 🖥️ UI Components

### 1. MCP Browser Component

```tsx
// apps/ui/app/components/studio/MCPBrowser.tsx

interface MCPBrowserProps {
  onConnect: (server: MCPServer) => void;
  onDisconnect: (serverId: string) => void;
}

const MCPBrowser: React.FC<MCPBrowserProps> = ({ onConnect, onDisconnect }) => {
  const { data: availableServers } = useMCPServers();
  const { data: userConnections } = useUserMCPConnections();
  
  return (
    <div className="mcp-browser">
      <Tabs>
        <Tab label="Available">
          <MCPServerList 
            servers={availableServers} 
            connections={userConnections}
            onConnect={onConnect}
          />
        </Tab>
        <Tab label="My Connections">
          <UserConnectionsList 
            connections={userConnections}
            onDisconnect={onDisconnect}
          />
        </Tab>
        <Tab label="Add Custom">
          <CustomMCPForm onSubmit={handleAddCustom} />
        </Tab>
      </Tabs>
    </div>
  );
};
```

### 2. Drag-and-Drop Tool Selector

```tsx
// Drag MCP tools to agent builder

const AgentToolSelector: React.FC = () => {
  const { data: userTools } = useUserAvailableTools();
  
  return (
    <DragDropContext onDragEnd={handleDragEnd}>
      <div className="tool-selector">
        {/* Available tools (draggable source) */}
        <Droppable droppableId="available-tools">
          {(provided) => (
            <div ref={provided.innerRef} {...provided.droppableProps}>
              {userTools.map((tool, index) => (
                <Draggable key={tool.id} draggableId={tool.id} index={index}>
                  {(provided) => (
                    <ToolCard
                      ref={provided.innerRef}
                      {...provided.draggableProps}
                      {...provided.dragHandleProps}
                      tool={tool}
                    />
                  )}
                </Draggable>
              ))}
            </div>
          )}
        </Droppable>
        
        {/* Agent tools (drop target) */}
        <Droppable droppableId="agent-tools">
          {(provided) => (
            <div ref={provided.innerRef} {...provided.droppableProps}>
              <h3>Agent Tools</h3>
              {/* Dropped tools appear here */}
            </div>
          )}
        </Droppable>
      </div>
    </DragDropContext>
  );
};
```

## 🔧 Backend API Endpoints

### MCP Management API

```python
# POST /api/mcp/servers/custom
# Add a custom MCP server for the user
{
    "name": "My CRM MCP",
    "endpoint": "https://crm-mcp.example.com",
    "transport": "http",
    "auth_type": "api_key"
}

# GET /api/mcp/servers/available
# List all servers available to this user
# Returns: built-in + user's custom + workspace shared

# POST /api/mcp/connections
# Connect user to an MCP server
{
    "server_id": "gmail-mcp",
    "oauth_code": "..." // From OAuth callback
}

# GET /api/mcp/connections
# List user's active connections

# DELETE /api/mcp/connections/{connection_id}
# Disconnect from an MCP

# POST /api/mcp/servers/discover
# Auto-discover tools from a server URL
{
    "endpoint": "https://my-mcp.example.com"
}
```

## 🔒 Security Considerations

### 1. User Isolation
- Each user's MCPs are isolated
- Connection credentials stored per-user
- Tools scoped to user's connections only

### 2. Custom MCP Validation
- Validate URLs (no internal network access)
- Rate limit tool discovery
- Sandbox stdio processes
- Require HTTPS for HTTP transport

### 3. Permission Model
```typescript
interface MCPPermissions {
  // Tool-level permissions
  allowed_tools: string[];       // Whitelist of tools
  blocked_tools: string[];       // Blacklist of tools
  
  // Operation permissions
  allow_read: boolean;
  allow_write: boolean;
  allow_delete: boolean;
  
  // Approval workflow
  require_hil: boolean;          // Human-in-the-loop for sensitive ops
  hil_operations: string[];      // Which operations need approval
}
```

## 📋 Implementation Phases

### Phase 1: Basic Connection Management (Week 1)
- [ ] User connection database schema
- [ ] API endpoints for connect/disconnect
- [ ] OAuth flow improvements
- [ ] UI: Connection status display

### Phase 2: Custom MCP Support (Week 2)
- [ ] Custom MCP registration API
- [ ] Tool auto-discovery
- [ ] stdio transport support
- [ ] UI: Add Custom MCP form

### Phase 3: Drag-and-Drop UI (Week 3)
- [ ] Draggable tool components
- [ ] Drop zones in agent builder
- [ ] Real-time tool preview
- [ ] Undo/redo support

### Phase 4: Marketplace & Sharing (Week 4+)
- [ ] MCP marketplace browser
- [ ] Workspace sharing
- [ ] Import/export configs
- [ ] Community MCP ratings

## 🎨 UI Mockup

```
┌──────────────────────────────────────────────────────────────┐
│ Agent Builder                                                 │
├──────────────────────────────────────────────────────────────┤
│                                                               │
│  ┌─────────────────┐    ┌─────────────────────────────────┐  │
│  │ Available MCPs  │    │ Agent Configuration              │  │
│  ├─────────────────┤    ├─────────────────────────────────┤  │
│  │                 │    │                                  │  │
│  │ 📧 Gmail     ✓  │    │  Name: Email Triage Assistant   │  │
│  │ 💬 Slack     ✓  │    │                                  │  │
│  │ 📁 GitHub    ○  │    │  Tools (drag here):              │  │
│  │ 📅 Calendar  ○  │    │  ┌──────────────────────────┐   │  │
│  │ 📋 ClickUp   ○  │    │  │ 📧 list_messages         │   │  │
│  │ ➕ Add Custom   │    │  │ 📧 search_emails         │   │  │
│  │                 │    │  │ 📧 archive_email         │   │  │
│  │ ─────────────── │    │  │ 💬 send_message          │   │  │
│  │ Gmail Tools:    │    │  └──────────────────────────┘   │  │
│  │ • list_messages │    │                                  │  │
│  │ • search_emails │    │  [Save Agent]                    │  │
│  │ • send_email    │    │                                  │  │
│  │ • archive_email │    └─────────────────────────────────┘  │
│  └─────────────────┘                                          │
│                                                               │
└──────────────────────────────────────────────────────────────┘
```

## 🔗 Related Documents

- [MCP User Isolation Guide](./MCP_USER_ISOLATION_GUIDE.md)
- [Open Source MCP Servers](./OPEN_SOURCE_MCP_SERVERS.md)
- [MCP Server Configuration](../services/mcp_gateway/src/servers/)

