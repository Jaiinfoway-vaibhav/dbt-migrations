---
sidebar_position: 3
---

# MCP Gateway API

The MCP Gateway orchestrates all Model Context Protocol servers, providing a unified interface for tool calls and resource access.

**Base URL:** `http://localhost:8005`

## Health Endpoint

### GET /health

```bash
curl http://localhost:8005/health
```

## Server Management

### GET /api/mcp/servers

List all registered MCP servers.

```bash
curl http://localhost:8005/api/mcp/servers
```

**Response:**
```json
{
  "servers": [
    {
      "name": "github-mcp",
      "status": "running",
      "tools": 12,
      "resources": 5,
      "uptime": 3600
    },
    {
      "name": "slack-mcp",
      "status": "running",
      "tools": 8,
      "resources": 3,
      "uptime": 3600
    }
  ]
}
```

### GET /api/mcp/servers/:name/status

Get detailed status of a specific server.

**Response:**
```json
{
  "name": "github-mcp",
  "status": "running",
  "version": "1.0.0",
  "tools": [
    {"name": "list_issues", "description": "List GitHub issues"},
    {"name": "create_issue", "description": "Create a new issue"}
  ],
  "resources": [
    {"uri": "github://repos/{owner}/{repo}", "description": "Repository info"}
  ],
  "health": {
    "last_check": "2025-12-30T10:00:00Z",
    "response_time_ms": 45
  }
}
```

## Tool Operations

### GET /api/mcp/tools

List all available tools across all servers.

**Response:**
```json
{
  "tools": [
    {
      "server": "github-mcp",
      "name": "list_issues",
      "description": "List GitHub issues",
      "inputSchema": {
        "type": "object",
        "properties": {
          "owner": {"type": "string"},
          "repo": {"type": "string"},
          "state": {"type": "string", "enum": ["open", "closed", "all"]}
        },
        "required": ["owner", "repo"]
      }
    }
  ]
}
```

### POST /api/mcp/call

Call an MCP tool.

**Request:**
```json
{
  "server": "github-mcp",
  "tool": "list_issues",
  "arguments": {
    "owner": "anthropics",
    "repo": "claude-code",
    "state": "open",
    "per_page": 5
  }
}
```

**Response:**
```json
{
  "result": {
    "issues": [
      {
        "number": 123,
        "title": "Feature request",
        "state": "open"
      }
    ]
  },
  "execution_time_ms": 250
}
```

## Resource Operations

### GET /api/mcp/resources

List all available resources.

**Response:**
```json
{
  "resources": [
    {
      "server": "github-mcp",
      "uri": "github://repos/{owner}/{repo}",
      "name": "Repository",
      "mimeType": "application/json"
    },
    {
      "server": "slack-mcp",
      "uri": "slack://channels/{channel_id}",
      "name": "Channel Info",
      "mimeType": "application/json"
    }
  ]
}
```

### POST /api/mcp/resources/read

Read an MCP resource.

**Request:**
```json
{
  "server": "github-mcp",
  "uri": "github://repos/anthropics/claude-code"
}
```

**Response:**
```json
{
  "contents": [
    {
      "uri": "github://repos/anthropics/claude-code",
      "mimeType": "application/json",
      "text": "{\"name\": \"claude-code\", \"stars\": 1000}"
    }
  ]
}
```

## Available MCP Servers

| Server | Tools | Description |
|--------|-------|-------------|
| `github-mcp` | 12 | Repository, issues, PRs |
| `slack-mcp` | 8 | Channels, messages |
| `jira-mcp` | 10 | Issues, projects, sprints |
| `notion-mcp` | 8 | Pages, databases, blocks |
| `drive-mcp` | 6 | Files, folders, search |
| `teams-mcp` | 7 | Messages, channels |
| `neo4j-mcp` | 5 | Graph queries |
| `pgvector-mcp` | 4 | Vector operations |
| `huggingface-mcp` | 6 | Models, datasets |
| `kaggle-mcp` | 5 | Datasets, competitions |
| `mermaid-mcp` | 6 | Diagram generation |

## Error Codes

| Code | Description |
|------|-------------|
| `SERVER_NOT_FOUND` | MCP server not registered |
| `SERVER_UNAVAILABLE` | Server is not running |
| `TOOL_NOT_FOUND` | Tool does not exist on server |
| `INVALID_ARGUMENTS` | Tool arguments validation failed |
| `EXECUTION_FAILED` | Tool execution error |
| `RESOURCE_NOT_FOUND` | Resource URI not found |
