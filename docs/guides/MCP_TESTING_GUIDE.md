# MCP Server Testing Guide

This guide explains how to test all MCP (Model Context Protocol) server connections in Intellibooks Studio.

## Prerequisites

Before testing MCP servers, ensure you have:

1. **Node.js 20+** installed
2. **Required API keys** configured in your `.env` file
3. **Docker running** (for database-dependent servers)

## Environment Variables

Create a `.env` file in the project root with all required credentials:

```bash
# ============================================
# MCP Server Credentials
# ============================================

# GitHub
GITHUB_TOKEN=ghp_xxxxxxxxxxxxxxxxxxxx

# Slack
SLACK_BOT_TOKEN=xoxb-xxxxxxxxxxxx
SLACK_APP_TOKEN=xapp-xxxxxxxxxxxx

# Jira
JIRA_HOST=https://your-org.atlassian.net
JIRA_EMAIL=your-email@company.com
JIRA_API_TOKEN=ATATT3xFfGF0xxxxxxxxxxxx

# Notion
NOTION_API_KEY=secret_xxxxxxxxxxxx

# Google Drive
GOOGLE_CLIENT_ID=xxxxxxxxxxxx.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=GOCSPX-xxxxxxxxxxxx
GOOGLE_REFRESH_TOKEN=1//xxxxxxxxxxxx

# Microsoft Teams
TEAMS_TENANT_ID=xxxxxxxxxxxx
TEAMS_CLIENT_ID=xxxxxxxxxxxx
TEAMS_CLIENT_SECRET=xxxxxxxxxxxx

# Gmail
GMAIL_CLIENT_ID=xxxxxxxxxxxx.apps.googleusercontent.com
GMAIL_CLIENT_SECRET=GOCSPX-xxxxxxxxxxxx
GMAIL_REFRESH_TOKEN=1//xxxxxxxxxxxx

# Zoom
ZOOM_ACCOUNT_ID=xxxxxxxxxxxx
ZOOM_CLIENT_ID=xxxxxxxxxxxx
ZOOM_CLIENT_SECRET=xxxxxxxxxxxx

# Zoho Mail
ZOHO_CLIENT_ID=xxxxxxxxxxxx
ZOHO_CLIENT_SECRET=xxxxxxxxxxxx
ZOHO_REFRESH_TOKEN=xxxxxxxxxxxx

# Zoho Cliq
ZOHO_CLIQ_CLIENT_ID=xxxxxxxxxxxx
ZOHO_CLIQ_CLIENT_SECRET=xxxxxxxxxxxx
ZOHO_CLIQ_REFRESH_TOKEN=xxxxxxxxxxxx

# Azure DevOps
AZURE_DEVOPS_ORG=your-org
AZURE_DEVOPS_PAT=xxxxxxxxxxxx

# Neo4j
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=devpassword123

# PostgreSQL (for pgvector)
DATABASE_URL=postgresql://admin:devpassword123@localhost:5433/intellibooks

# Kaggle
KAGGLE_USERNAME=your-username
KAGGLE_KEY=xxxxxxxxxxxx

# Hugging Face
HUGGINGFACE_TOKEN=hf_xxxxxxxxxxxx

# Local Filesystem
FS_BASE_PATH=/path/to/allowed/directory
```

## Quick Start: Test All Servers

Run the automated test script:

```bash
# Install dependencies first
cd mcp-servers
for dir in */; do
  cd "$dir"
  npm install
  cd ..
done

# Run the test script
node scripts/test-mcp-servers.js
```

## Manual Testing

### 1. GitHub MCP

```bash
cd mcp-servers/github-mcp
npm install
npm run dev

# In another terminal, test with:
echo '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | npm run start
```

**Test Tool Call:**
```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "list_issues",
    "arguments": {
      "owner": "anthropics",
      "repo": "claude-code",
      "per_page": 3
    }
  }
}
```

### 2. Slack MCP

```bash
cd mcp-servers/slack-mcp
npm install
npm run dev
```

**Test Tool Call:**
```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "list_channels",
    "arguments": {
      "limit": 5
    }
  }
}
```

### 3. Jira MCP

```bash
cd mcp-servers/jira-mcp
npm install
npm run dev
```

**Test Tool Call:**
```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "list_projects",
    "arguments": {}
  }
}
```

### 4. Notion MCP

```bash
cd mcp-servers/notion-mcp
npm install
npm run dev
```

**Test Tool Call:**
```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "search",
    "arguments": {
      "query": "test",
      "pageSize": 5
    }
  }
}
```

### 5. Google Drive MCP

```bash
cd mcp-servers/drive-mcp
npm install
npm run dev
```

**Test Tool Call:**
```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "list_files",
    "arguments": {
      "pageSize": 5
    }
  }
}
```

### 6. Microsoft Teams MCP

```bash
cd mcp-servers/teams-mcp
npm install
npm run dev
```

**Test Tool Call:**
```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "list_teams",
    "arguments": {}
  }
}
```

### 7. Neo4j MCP

**Prerequisites:** Start Neo4j container first:
```bash
cd infrastructure/docker
docker-compose up neo4j -d
```

```bash
cd mcp-servers/neo4j-mcp
npm install
npm run dev
```

**Test Tool Call:**
```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "run_query",
    "arguments": {
      "query": "MATCH (n) RETURN count(n) as nodeCount"
    }
  }
}
```

### 8. pgvector MCP

**Prerequisites:** Start PostgreSQL container first:
```bash
cd infrastructure/docker
docker-compose up postgres -d
```

```bash
cd mcp-servers/pgvector-mcp
npm install
npm run dev
```

**Test Tool Call:**
```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "get_stats",
    "arguments": {}
  }
}
```

### 9. Local Filesystem MCP

```bash
cd mcp-servers/localfs-mcp
npm install
FS_BASE_PATH=/tmp npm run dev
```

**Test Tool Call:**
```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "list_directory",
    "arguments": {
      "path": "/"
    }
  }
}
```

### 10. Hugging Face MCP

```bash
cd mcp-servers/huggingface-mcp
npm install
npm run dev
```

**Test Tool Call:**
```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "search_models",
    "arguments": {
      "search": "llama",
      "limit": 5
    }
  }
}
```

### 11. Kaggle MCP

**Prerequisites:** Install Kaggle CLI:
```bash
pip install kaggle
```

```bash
cd mcp-servers/kaggle-mcp
npm install
npm run dev
```

**Test Tool Call:**
```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "list_datasets",
    "arguments": {
      "search": "titanic",
      "pageSize": 5
    }
  }
}
```

## Automated Test Script

Create a test script at `scripts/test-mcp-servers.js`:

```javascript
#!/usr/bin/env node

const { spawn } = require('child_process');
const path = require('path');

const servers = [
  { name: 'github-mcp', env: { GITHUB_TOKEN: process.env.GITHUB_TOKEN } },
  { name: 'slack-mcp', env: { SLACK_BOT_TOKEN: process.env.SLACK_BOT_TOKEN } },
  { name: 'jira-mcp', env: {
      JIRA_HOST: process.env.JIRA_HOST,
      JIRA_EMAIL: process.env.JIRA_EMAIL,
      JIRA_API_TOKEN: process.env.JIRA_API_TOKEN,
    }
  },
  { name: 'notion-mcp', env: { NOTION_API_KEY: process.env.NOTION_API_KEY } },
  { name: 'neo4j-mcp', env: {
      NEO4J_URI: process.env.NEO4J_URI || 'bolt://localhost:7687',
      NEO4J_USER: process.env.NEO4J_USER || 'neo4j',
      NEO4J_PASSWORD: process.env.NEO4J_PASSWORD,
    }
  },
  { name: 'pgvector-mcp', env: { DATABASE_URL: process.env.DATABASE_URL } },
  { name: 'localfs-mcp', env: { FS_BASE_PATH: process.env.FS_BASE_PATH || '/tmp' } },
  { name: 'huggingface-mcp', env: { HUGGINGFACE_TOKEN: process.env.HUGGINGFACE_TOKEN } },
];

async function testServer(server) {
  return new Promise((resolve) => {
    const cwd = path.join(__dirname, '..', 'mcp-servers', server.name);

    console.log(`\n🧪 Testing ${server.name}...`);

    // Check if credentials are set
    const missingEnv = Object.entries(server.env)
      .filter(([_, v]) => !v)
      .map(([k]) => k);

    if (missingEnv.length > 0) {
      console.log(`  ⚠️  Missing env vars: ${missingEnv.join(', ')}`);
      resolve({ name: server.name, status: 'skipped', reason: 'Missing credentials' });
      return;
    }

    // Try to build
    const build = spawn('npm', ['run', 'build'], {
      cwd,
      env: { ...process.env, ...server.env },
      stdio: 'pipe',
    });

    let buildOutput = '';
    build.stderr.on('data', (data) => { buildOutput += data.toString(); });

    build.on('close', (code) => {
      if (code === 0) {
        console.log(`  ✅ ${server.name} build successful`);
        resolve({ name: server.name, status: 'success' });
      } else {
        console.log(`  ❌ ${server.name} build failed`);
        resolve({ name: server.name, status: 'failed', reason: buildOutput });
      }
    });

    build.on('error', (err) => {
      console.log(`  ❌ ${server.name} error: ${err.message}`);
      resolve({ name: server.name, status: 'error', reason: err.message });
    });
  });
}

async function main() {
  console.log('🚀 MCP Server Test Suite\n');
  console.log('='.repeat(50));

  const results = [];

  for (const server of servers) {
    const result = await testServer(server);
    results.push(result);
  }

  console.log('\n' + '='.repeat(50));
  console.log('\n📊 Test Summary:\n');

  const success = results.filter(r => r.status === 'success');
  const failed = results.filter(r => r.status === 'failed');
  const skipped = results.filter(r => r.status === 'skipped');

  console.log(`  ✅ Passed: ${success.length}`);
  console.log(`  ❌ Failed: ${failed.length}`);
  console.log(`  ⏭️  Skipped: ${skipped.length}`);

  if (failed.length > 0) {
    console.log('\n❌ Failed servers:');
    failed.forEach(r => console.log(`  - ${r.name}: ${r.reason?.substring(0, 100)}`));
  }

  if (skipped.length > 0) {
    console.log('\n⏭️  Skipped servers (missing credentials):');
    skipped.forEach(r => console.log(`  - ${r.name}: ${r.reason}`));
  }
}

main().catch(console.error);
```

## Testing with Claude Code

To test MCP servers with Claude Code:

1. **Configure Claude Code settings** (`.claude/settings.json`):

```json
{
  "mcpServers": {
    "github": {
      "command": "node",
      "args": ["./mcp-servers/github-mcp/dist/index.js"],
      "env": {
        "GITHUB_TOKEN": "${GITHUB_TOKEN}"
      }
    },
    "jira": {
      "command": "node",
      "args": ["./mcp-servers/jira-mcp/dist/index.js"],
      "env": {
        "JIRA_HOST": "${JIRA_HOST}",
        "JIRA_EMAIL": "${JIRA_EMAIL}",
        "JIRA_API_TOKEN": "${JIRA_API_TOKEN}"
      }
    },
    "notion": {
      "command": "node",
      "args": ["./mcp-servers/notion-mcp/dist/index.js"],
      "env": {
        "NOTION_API_KEY": "${NOTION_API_KEY}"
      }
    }
  }
}
```

2. **Restart Claude Code** and test:

```
> List my GitHub issues
> Search Notion for "meeting notes"
> Show Jira projects
```

## Troubleshooting

### Common Issues

1. **"ECONNREFUSED" errors**
   - Ensure Docker containers are running for database-dependent servers
   - Check that the correct ports are exposed

2. **"401 Unauthorized" errors**
   - Verify API tokens are correct and not expired
   - Check token permissions/scopes

3. **"Module not found" errors**
   - Run `npm install` in the server directory
   - Ensure you've run `npm run build`

4. **"CORS errors" (browser testing)**
   - MCP servers use stdio, not HTTP
   - Use the CLI or Claude Code for testing

### Debug Mode

Enable debug logging:

```bash
DEBUG=* npm run dev
```

### Health Check Script

Run a quick health check on all servers:

```bash
#!/bin/bash
echo "🔍 MCP Server Health Check"

for dir in mcp-servers/*/; do
  name=$(basename "$dir")
  if [ -f "$dir/package.json" ]; then
    if [ -d "$dir/dist" ] || [ -d "$dir/node_modules" ]; then
      echo "✅ $name - ready"
    else
      echo "⚠️  $name - needs npm install/build"
    fi
  fi
done
```

## Integration Tests

For comprehensive integration testing, use the test suite in `services/mcp-gateway/tests/`:

```bash
cd services/mcp-gateway
npm test
```

This runs end-to-end tests against all configured MCP servers.
