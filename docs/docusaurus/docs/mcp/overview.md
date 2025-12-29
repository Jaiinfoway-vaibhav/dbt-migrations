---
sidebar_position: 1
---

# MCP Servers Overview

Intellibooks Studio uses the **Model Context Protocol (MCP)** to integrate with external services. Each MCP server exposes tools and resources that can be used by AI agents.

## What is MCP?

MCP (Model Context Protocol) is an open protocol for connecting AI models to external tools and data sources. It provides:

- **Tools**: Actions that can be executed (e.g., create issue, send message)
- **Resources**: Data that can be read (e.g., list files, get document)
- **Prompts**: Pre-defined prompts for common tasks

## Available MCP Servers

| Server | Description | Tools | Resources |
|--------|-------------|-------|-----------|
| **github-mcp** | GitHub integration | 10 | 0 |
| **slack-mcp** | Slack messaging | 8 | 2 |
| **jira-mcp** | Jira project management | 14 | 2 |
| **notion-mcp** | Notion workspace | 13 | 1 |
| **drive-mcp** | Google Drive | 7 | 1 |
| **teams-mcp** | Microsoft Teams | 9 | 1 |
| **gmail-mcp** | Gmail | 6 | 1 |
| **zoom-mcp** | Zoom meetings | 8 | 1 |
| **neo4j-mcp** | Neo4j graph database | 6 | 2 |
| **pgvector-mcp** | PostgreSQL vectors | 9 | 3 |
| **localfs-mcp** | Local filesystem | 10 | 1 |
| **huggingface-mcp** | Hugging Face Hub | 15 | 2 |
| **kaggle-mcp** | Kaggle datasets | 14 | 1 |

## Architecture

```mermaid
sequenceDiagram
    participant Agent
    participant Gateway as MCP Gateway
    participant Server as MCP Server
    participant API as External API

    Agent->>Gateway: Call tool
    Gateway->>Server: Forward request
    Server->>API: API call
    API-->>Server: Response
    Server-->>Gateway: Tool result
    Gateway-->>Agent: Return result
```

## Configuration

All MCP servers are configured via environment variables. See the [Configuration Guide](/docs/getting-started/configuration) for details.

### Example Configuration

```bash
# GitHub
GITHUB_TOKEN=ghp_xxxx

# Jira
JIRA_HOST=https://your-org.atlassian.net
JIRA_EMAIL=user@company.com
JIRA_API_TOKEN=xxxx

# Notion
NOTION_API_KEY=secret_xxxx
```

## Running MCP Servers

### Development Mode

```bash
cd mcp-servers/github-mcp
npm install
npm run dev
```

### Production Mode

```bash
cd mcp-servers/github-mcp
npm install
npm run build
npm start
```

### With Claude Code

Configure in `.claude/settings.json`:

```json
{
  "mcpServers": {
    "github": {
      "command": "node",
      "args": ["./mcp-servers/github-mcp/dist/index.js"],
      "env": {
        "GITHUB_TOKEN": "${GITHUB_TOKEN}"
      }
    }
  }
}
```

## Testing

See the [MCP Testing Guide](/docs/mcp/testing) for comprehensive testing instructions.

```bash
# Quick test
cd mcp-servers/github-mcp
echo '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | npm start
```

## Creating Custom MCP Servers

1. Create a new directory: `mcp-servers/my-mcp/`
2. Initialize with `package.json`
3. Implement the MCP server using `@modelcontextprotocol/sdk`
4. Define tools, resources, and prompts

See existing servers for examples.
