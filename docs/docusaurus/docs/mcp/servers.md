---
sidebar_position: 2
---

# MCP Servers

Complete list of all MCP (Model Context Protocol) servers available in Intellibooks Studio.

## Available Servers

### Code & Development

| Server | Location | Purpose |
|--------|----------|---------|
| GitHub | `mcp-servers/github-mcp/` | Repository access, issues, PRs |
| Azure DevOps | `mcp-servers/azure-devops-mcp/` | Azure DevOps projects and repos |
| Jira | `mcp-servers/jira-mcp/` | Issue tracking and project management |

### Communication

| Server | Location | Purpose |
|--------|----------|---------|
| Slack | `mcp-servers/slack-mcp/` | Channel messages and threads |
| Teams | `mcp-servers/teams-mcp/` | Microsoft Teams messages |
| Gmail | `mcp-servers/gmail-mcp/` | Email access and search |
| Zoho Mail | `mcp-servers/zoho-mail-mcp/` | Zoho email integration |
| Zoho Cliq | `mcp-servers/zoho-cliq-mcp/` | Zoho chat integration |
| Zoom | `mcp-servers/zoom-mcp/` | Meetings and recordings |

### Project Management

| Server | Location | Purpose |
|--------|----------|---------|
| Notion | `mcp-servers/notion-mcp/` | Pages, databases, blocks |
| ClickUp | `mcp-servers/clickup-mcp/` | Tasks and projects |

### Storage

| Server | Location | Purpose |
|--------|----------|---------|
| Google Drive | `mcp-servers/drive-mcp/` | File access and search |
| Local Filesystem | `mcp-servers/localfs-mcp/` | Local file operations |

### Databases

| Server | Location | Purpose |
|--------|----------|---------|
| Neo4j | `mcp-servers/neo4j-mcp/` | Graph database queries |
| pgvector | `mcp-servers/pgvector-mcp/` | Vector similarity search |
| Database | `mcp-servers/database-mcp/` | General SQL database access |
| ChromaDB | `mcp-servers/chromadb-mcp/` | Vector database operations |

### Machine Learning

| Server | Location | Purpose |
|--------|----------|---------|
| Hugging Face | `mcp-servers/huggingface-mcp/` | Models, datasets, inference |
| Kaggle | `mcp-servers/kaggle-mcp/` | Datasets, competitions, kernels |

### Utilities

| Server | Location | Purpose |
|--------|----------|---------|
| Mermaid | `mcp-servers/mermaid-mcp/` | Diagram generation |

## Server Structure

Each MCP server follows this structure:

```
mcp-servers/[name]-mcp/
├── src/
│   └── index.ts      # Main server implementation
├── package.json       # Dependencies
├── tsconfig.json      # TypeScript config
├── Dockerfile         # Container build
└── README.md          # Server documentation
```

## Building Servers

```bash
# Build single server
cd mcp-servers/github-mcp
npm install
npm run build

# Build all servers
cd mcp-servers
for d in */; do
  cd "$d" && npm install && npm run build && cd ..
done
```

## Server Configuration

### Environment Variables

Each server may require specific environment variables:

```bash
# GitHub
GITHUB_TOKEN=ghp_xxx

# Slack
SLACK_BOT_TOKEN=xoxb-xxx

# Notion
NOTION_API_KEY=secret_xxx

# Jira
JIRA_HOST=your-org.atlassian.net
JIRA_EMAIL=your-email@example.com
JIRA_API_TOKEN=xxx

# Hugging Face
HUGGINGFACE_TOKEN=hf_xxx

# Kaggle
KAGGLE_USERNAME=your-username
KAGGLE_KEY=xxx
```

## Adding New Servers

1. Create directory structure:
   ```bash
   mkdir -p mcp-servers/new-mcp/src
   ```

2. Create `package.json`:
   ```json
   {
     "name": "@intellibooks/new-mcp",
     "version": "1.0.0",
     "main": "dist/index.js",
     "scripts": {
       "build": "tsc",
       "start": "node dist/index.js"
     },
     "dependencies": {
       "@modelcontextprotocol/sdk": "^1.0.0"
     }
   }
   ```

3. Implement `src/index.ts`:
   ```typescript
   import { Server } from "@modelcontextprotocol/sdk/server/index.js";
   import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";

   const server = new Server(
     { name: "new-mcp", version: "1.0.0" },
     { capabilities: { tools: {} } }
   );

   // Add tool handlers...

   async function main() {
     const transport = new StdioServerTransport();
     await server.connect(transport);
   }

   main().catch(console.error);
   ```

4. Add Dockerfile for containerization

5. Register in MCP Gateway configuration

## Testing Servers

Test MCP servers with the MCP Inspector or directly.

```bash
# Run server directly
cd mcp-servers/github-mcp
npm run start

# Test with MCP Inspector
npx @modelcontextprotocol/inspector mcp-servers/github-mcp/dist/index.js
```
