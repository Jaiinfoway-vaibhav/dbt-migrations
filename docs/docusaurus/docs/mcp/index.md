---
sidebar_position: 0
slug: /mcp
---

# MCP Servers

Model Context Protocol (MCP) servers for external integrations in Intellibooks Studio.

## What is MCP?

MCP (Model Context Protocol) is a standard for connecting AI models to external tools and data sources. Intellibooks Studio uses MCP to integrate with 20+ external services.

## Available Servers

### By Category

| Category | Servers |
|----------|---------|
| **Code & Development** | GitHub, Azure DevOps, Jira |
| **Communication** | Slack, Teams, Gmail, Zoho Mail, Zoho Cliq, Zoom |
| **Project Management** | Notion, ClickUp |
| **Storage** | Google Drive, Local Filesystem |
| **Databases** | Neo4j, pgvector, Database, ChromaDB |
| **Machine Learning** | Hugging Face, Kaggle |
| **Utilities** | Mermaid (diagrams) |

**Total: 22 MCP servers**

## Quick Start

```bash
# Build a server
cd mcp-servers/github-mcp
npm install
npm run build

# Test with MCP Inspector
npx @modelcontextprotocol/inspector mcp-servers/github-mcp/dist/index.js
```

## Documentation

- [MCP Overview](./overview) - Introduction to Model Context Protocol
- [All MCP Servers](./servers) - Complete list with configuration details
