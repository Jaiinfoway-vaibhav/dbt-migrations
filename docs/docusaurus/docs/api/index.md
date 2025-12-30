---
sidebar_position: 0
slug: /api
---

# API Reference

API documentation for all Intellibooks Studio services.

## Services

| Service | Port | Description | Docs |
|---------|------|-------------|------|
| RAG Service | 8002 | Document processing, search, query | [View →](./rag-service) |
| WebSocket | 8004 | Real-time chat and streaming | [View →](./websocket) |
| MCP Gateway | 8005 | MCP server orchestration | [View →](./mcp-gateway) |
| Context Aggregator | 8006 | Multi-source context building | Coming soon |
| Agent Factory | 8007 | Dynamic agent creation | Coming soon |

## Quick Start

### Authentication

Most endpoints require Bearer token authentication:

```bash
curl -H "Authorization: Bearer YOUR_TOKEN" http://localhost:8002/api/rag/documents
```

### Health Checks

All services expose health endpoints:

```bash
curl http://localhost:8002/health
curl http://localhost:8004/health
curl http://localhost:8005/health
```

## Postman Collections

Import these collections for easy API testing:

- **RAG Service**: `docs/api/postman/intellibooks-rag.postman_collection.json`
- **WebSocket**: `docs/api/postman/intellibooks-websocket.postman_collection.json`
- **MCP Gateway**: `docs/api/postman/intellibooks-mcp-gateway.postman_collection.json`
- **Environment**: `docs/api/postman/intellibooks-environment.postman_environment.json`

## API Documentation

- [API Overview](./overview) - Common patterns, authentication, rate limiting
- [RAG Service API](./rag-service) - Document upload, search, query endpoints
- [MCP Gateway API](./mcp-gateway) - MCP servers, tools, resources
- [WebSocket API](./websocket) - Real-time chat protocol
