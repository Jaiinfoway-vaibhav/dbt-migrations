---
sidebar_position: 1
---

# API Overview

Intellibooks Studio exposes multiple REST APIs across its microservices architecture. All services are built with FastAPI and provide OpenAPI documentation.

## Services

### Core Services

| Service | Port | Base URL | Description |
|---------|------|----------|-------------|
| **Agents** | 8001 | `http://localhost:8001` | AI agent orchestration, transcription, summarization |
| **RAG Service** | 8002 | `http://localhost:8002` | Document processing, vector search, semantic queries |
| **WebSocket** | 8004 | `http://localhost:8004` | Real-time chat, streaming, meeting transcription |
| **MCP Gateway** | 8005 | `http://localhost:8005` | MCP server orchestration and routing |
| **Context Aggregator** | 8006 | `http://localhost:8006` | Multi-source context gathering |
| **Agent Factory** | 8007 | `http://localhost:8007` | Dynamic agent creation and management |

### Intelligence Services

| Service | Port | Base URL | Description |
|---------|------|----------|-------------|
| **Daily Briefing** | 8008 | `http://localhost:8008` | Activity aggregation, insights, daily summaries |
| **Intelligence Engine** | 8016 | `http://localhost:8016` | Role-based intelligence, analytics |
| **Knowledge Graph** | 8020 | `http://localhost:8020` | Neo4j operations, entity/relationship management |
| **Activity Hub** | 8021 | `http://localhost:8021` | Activity event logging and streaming |

### Communication Services

| Service | Port | Base URL | Description |
|---------|------|----------|-------------|
| **Communication** | 8010 | `http://localhost:8010` | Unified email, messaging, calendar, task management |

### Frontend

| Service | Port | Base URL | Description |
|---------|------|----------|-------------|
| **UI (Next.js)** | 3000 | `http://localhost:3000` | Main web application |
| **Documentation** | 3030 | `http://localhost:3030` | Docusaurus documentation site |

## Authentication

### User Authentication

Most endpoints require authentication via Clerk:

```bash
# Include Clerk session token
curl -H "Authorization: Bearer YOUR_CLERK_TOKEN" \
  http://localhost:8002/api/documents
```

### OAuth Integration

External service integrations use Nango for OAuth:
- Users connect accounts in Settings → Integrations
- Tokens managed centrally by Nango
- Services fetch tokens on-demand from Nango

### Service-to-Service

Internal services communicate via:
- Direct HTTP calls (trusted network)
- Shared API keys (optional)

## OpenAPI Documentation

All services provide interactive API documentation via Swagger UI:

| Service | Swagger UI URL |
|---------|---------------|
| RAG Service | http://localhost:8002/docs |
| Agents | http://localhost:8001/docs |
| WebSocket | http://localhost:8004/docs |
| MCP Gateway | http://localhost:8005/docs |
| Daily Briefing | http://localhost:8008/docs |
| Knowledge Graph | http://localhost:8020/docs |
| Communication | http://localhost:8010/docs |
| Intelligence Engine | http://localhost:8016/docs |

## Common Response Formats

### Success Response

```json
{
  "success": true,
  "data": { ... },
  "message": "Operation completed successfully"
}
```

### Error Response

```json
{
  "error": "Error description",
  "code": "ERROR_CODE",
  "details": { ... }
}
```

### Paginated Response

```json
{
  "success": true,
  "data": [...],
  "total": 100,
  "page": 1,
  "page_size": 50,
  "has_more": true
}
```

## Health Checks

All services expose health endpoints for monitoring:

### Basic Health Check

```http
GET /health
```

**Response:**
```json
{
  "status": "healthy",
  "service": "rag-service",
  "version": "1.0.0",
  "timestamp": "2026-01-10T10:00:00Z"
}
```

### Detailed Health Check

```http
GET /api/health
```

**Response:**
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "uptime_seconds": 3600,
  "dependencies": {
    "database": "connected",
    "redis": "connected",
    "neo4j": "connected"
  },
  "metrics": {
    "requests_per_minute": 45,
    "avg_response_time_ms": 125
  }
}
```

## Rate Limiting

Rate limits vary by service and authentication status:

### Public Endpoints
- **Default**: 100 requests/minute per IP
- **Burst**: 20 requests/second

### Authenticated Endpoints
- **Default**: 1000 requests/minute per user
- **Burst**: 50 requests/second

### Special Endpoints
- **Streaming (WebSocket)**: 10 concurrent connections per user
- **Document Ingestion**: 50 requests/minute
- **Graph Queries**: 200 requests/minute
- **Email/Messaging**: 100 requests/minute

### Rate Limit Headers

Responses include rate limit information:

```http
X-RateLimit-Limit: 1000
X-RateLimit-Remaining: 847
X-RateLimit-Reset: 1641801660
```

### Rate Limit Exceeded

```json
{
  "error": "Rate limit exceeded",
  "limit": 1000,
  "window_seconds": 60,
  "retry_after_seconds": 42
}
```

## API Versioning

APIs use URL path versioning:

```
http://localhost:8002/api/v1/documents
http://localhost:8002/api/v2/documents
```

Current version: **v1** (default, omit version in path)

## CORS Configuration

CORS is configured for development:

```
Access-Control-Allow-Origin: http://localhost:3000
Access-Control-Allow-Methods: GET, POST, PUT, DELETE, OPTIONS
Access-Control-Allow-Headers: Content-Type, Authorization
Access-Control-Max-Age: 3600
```

## Error Codes

### HTTP Status Codes

| Code | Meaning | Common Causes |
|------|---------|---------------|
| 200 | Success | Request completed successfully |
| 201 | Created | Resource created successfully |
| 400 | Bad Request | Invalid request format, missing required fields |
| 401 | Unauthorized | Missing or invalid authentication |
| 403 | Forbidden | Insufficient permissions |
| 404 | Not Found | Resource does not exist |
| 429 | Too Many Requests | Rate limit exceeded |
| 500 | Internal Server Error | Server error, check logs |
| 503 | Service Unavailable | Service temporarily down |

### Application Error Codes

| Code | Description |
|------|-------------|
| `INVALID_REQUEST` | Request validation failed |
| `AUTH_REQUIRED` | Authentication required |
| `PERMISSION_DENIED` | Insufficient permissions |
| `RESOURCE_NOT_FOUND` | Requested resource not found |
| `OAUTH_NOT_CONNECTED` | OAuth connection missing or expired |
| `RATE_LIMIT_EXCEEDED` | Too many requests |
| `DATABASE_ERROR` | Database operation failed |
| `EXTERNAL_API_ERROR` | External service error |
| `PROCESSING_ERROR` | Background processing error |

## Quick Start Examples

### RAG Query

```bash
curl -X POST http://localhost:8002/api/query \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What are the main features of the platform?",
    "max_chunks": 5
  }'
```

### Send Email

```bash
curl -X POST http://localhost:8010/api/email/send \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user@example.com",
    "to": ["recipient@example.com"],
    "subject": "Hello",
    "body": "Message content",
    "source": "gmail"
  }'
```

### Get Knowledge Graph Stats

```bash
curl http://localhost:8020/api/graph/stats
```

### Generate Daily Briefing

```bash
curl -X POST "http://localhost:8008/api/daily-briefing/generate?user_id=user@example.com&hours=24"
```

### WebSocket Chat

```javascript
const ws = new WebSocket('ws://localhost:8004/ws/chat/session_123');

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  console.log('Message:', data.content);
};

ws.send(JSON.stringify({
  type: 'message',
  content: 'Hello, AI!'
}));
```

## Service Dependencies

### Dependency Graph

```
UI (3000)
├── RAG (8002)
│   ├── PostgreSQL
│   ├── Redis
│   └── Ray
├── WebSocket (8004)
│   └── Agents (8001)
├── Knowledge Graph (8020)
│   └── Neo4j
├── Intelligence Engine (8016)
│   └── Neo4j
└── Daily Briefing (8008)
    ├── PostgreSQL
    ├── Neo4j
    ├── Context Aggregator (8006)
    │   └── MCP Gateway (8005)
    │       └── 20+ MCP Servers
    └── Knowledge Graph (8020)

Communication (8010)
└── MCP Gateway (8005)
```

## Best Practices

### 1. Error Handling

Always handle errors gracefully:

```python
import httpx

async def safe_api_call():
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get("http://localhost:8002/health")
            response.raise_for_status()
            return response.json()
    except httpx.HTTPStatusError as e:
        print(f"HTTP error: {e.response.status_code}")
    except httpx.RequestError as e:
        print(f"Request error: {e}")
```

### 2. Retry Logic

Implement exponential backoff for transient errors:

```python
import asyncio

async def retry_request(url, max_retries=3):
    for attempt in range(max_retries):
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(url)
                response.raise_for_status()
                return response.json()
        except Exception as e:
            if attempt == max_retries - 1:
                raise
            await asyncio.sleep(2 ** attempt)  # Exponential backoff
```

### 3. Rate Limit Handling

Respect rate limits:

```python
async def handle_rate_limit(response):
    if response.status_code == 429:
        retry_after = int(response.headers.get('X-RateLimit-Reset', 60))
        await asyncio.sleep(retry_after)
        # Retry request
```

### 4. Batch Operations

Use batch endpoints when available:

```python
# Instead of multiple requests
for doc in documents:
    await client.post("/api/ingest", json={"document": doc})

# Use batch endpoint
await client.post("/api/ingest/batch", json={"documents": documents})
```

## API Documentation Links

Detailed documentation for each service:

- [RAG Service API](./rag-service) - Document processing and semantic search
- [WebSocket Service API](./websocket) - Real-time communication
- [MCP Gateway API](./mcp-gateway) - MCP server integration
- [Daily Briefing API](./daily-briefing) - Activity aggregation and insights
- [Knowledge Graph API](./knowledge-graph) - Graph operations and intelligence
- [Communication Service API](./communication) - Email, messaging, calendar, tasks

## Support

For API support:
- Check service logs: `docker-compose logs -f <service-name>`
- Review OpenAPI docs: `http://localhost:<port>/docs`
- Search GitHub Issues: [Issues](https://github.com/intellibooks/intellibooks-studio/issues)
