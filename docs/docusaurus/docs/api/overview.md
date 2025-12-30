---
sidebar_position: 1
---

# API Overview

Intellibooks Studio exposes multiple REST APIs across its microservices architecture.

## Services

| Service | Port | Base URL | Description |
|---------|------|----------|-------------|
| RAG Service | 8002 | `http://localhost:8002` | Document processing, search, and query |
| WebSocket Service | 8004 | `http://localhost:8004` | Real-time chat and streaming |
| MCP Gateway | 8005 | `http://localhost:8005` | MCP server orchestration |
| Context Aggregator | 8006 | `http://localhost:8006` | Multi-source context building |
| Agent Factory | 8007 | `http://localhost:8007` | Dynamic agent creation |

## Authentication

Most endpoints require Bearer token authentication:

```bash
curl -H "Authorization: Bearer YOUR_TOKEN" http://localhost:8002/api/rag/documents
```

## Postman Collections

Import these collections into Postman for easy API testing:

| Collection | Description |
|------------|-------------|
| [RAG Service](https://github.com/intellibooks/intellibooks-studio/blob/main/docs/api/postman/intellibooks-rag.postman_collection.json) | Document upload, search, query endpoints |
| [WebSocket Service](https://github.com/intellibooks/intellibooks-studio/blob/main/docs/api/postman/intellibooks-websocket.postman_collection.json) | Chat, sessions, REST fallback endpoints |
| [MCP Gateway](https://github.com/intellibooks/intellibooks-studio/blob/main/docs/api/postman/intellibooks-mcp-gateway.postman_collection.json) | MCP servers, tools, resources endpoints |
| [Environment](https://github.com/intellibooks/intellibooks-studio/blob/main/docs/api/postman/intellibooks-environment.postman_environment.json) | Environment variables template |

### Importing Collections

1. Open Postman
2. Click **Import** button
3. Select the JSON files from `docs/api/postman/`
4. Import the environment file and set your variables

## Common Response Formats

### Success Response

```json
{
  "status": "success",
  "data": { ... }
}
```

### Error Response

```json
{
  "status": "error",
  "message": "Error description",
  "code": "ERROR_CODE"
}
```

## Rate Limiting

- Default: 100 requests/minute per IP
- Authenticated: 1000 requests/minute per user
- Streaming endpoints: 10 concurrent connections

## Health Checks

All services expose health endpoints:

```bash
# Basic health check
GET /health

# Detailed API health
GET /api/health
```

Example response:

```json
{
  "status": "healthy",
  "version": "1.0.0",
  "uptime": 3600,
  "dependencies": {
    "database": "connected",
    "redis": "connected"
  }
}
```
