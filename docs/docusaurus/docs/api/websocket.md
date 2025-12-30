---
sidebar_position: 4
---

# WebSocket Service API

The WebSocket service handles real-time chat communication with streaming responses.

**Base URL:** `http://localhost:8004`
**WebSocket URL:** `ws://localhost:8004/ws`

## HTTP Endpoints

### GET /health

Health check.

### GET /api/chat/history

Get chat history for a session.

**Query Parameters:**
- `session_id` (required): Session identifier

```bash
curl "http://localhost:8004/api/chat/history?session_id=SESSION_ID"
```

**Response:**
```json
{
  "messages": [
    {
      "id": "msg_123",
      "role": "user",
      "content": "Hello, how can you help me?",
      "timestamp": "2025-12-30T10:00:00Z"
    },
    {
      "id": "msg_124",
      "role": "assistant",
      "content": "I can help you with...",
      "timestamp": "2025-12-30T10:00:05Z"
    }
  ]
}
```

### POST /api/chat/message

Send a message via REST (fallback for non-WebSocket clients).

**Request:**
```json
{
  "message": "Hello, how can you help me?",
  "session_id": "SESSION_ID"
}
```

**Response:**
```json
{
  "id": "msg_125",
  "role": "assistant",
  "content": "I can help you with...",
  "timestamp": "2025-12-30T10:00:10Z"
}
```

## Session Endpoints

### POST /api/sessions

Create a new chat session.

**Request:**
```json
{
  "name": "New Chat Session"
}
```

**Response:**
```json
{
  "session_id": "sess_abc123",
  "name": "New Chat Session",
  "created_at": "2025-12-30T10:00:00Z"
}
```

### GET /api/sessions

List all sessions.

### GET /api/sessions/:id

Get session details.

### DELETE /api/sessions/:id

Delete a session.

## WebSocket Protocol

### Connection

```javascript
const ws = new WebSocket('ws://localhost:8004/ws?session_id=SESSION_ID');
```

### Message Types

#### Client to Server

**Send Message:**
```json
{
  "type": "message",
  "content": "What is machine learning?"
}
```

**Ping:**
```json
{
  "type": "ping"
}
```

#### Server to Client

**Message Response (Streaming):**
```json
{
  "type": "chunk",
  "content": "Machine",
  "message_id": "msg_123"
}
```

**Message Complete:**
```json
{
  "type": "complete",
  "message_id": "msg_123",
  "full_content": "Machine learning is..."
}
```

**Error:**
```json
{
  "type": "error",
  "code": "RATE_LIMITED",
  "message": "Too many requests"
}
```

**Pong:**
```json
{
  "type": "pong"
}
```

### Example Client

```javascript
const ws = new WebSocket('ws://localhost:8004/ws?session_id=my-session');

ws.onopen = () => {
  console.log('Connected');
  ws.send(JSON.stringify({
    type: 'message',
    content: 'Hello!'
  }));
};

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);

  if (data.type === 'chunk') {
    // Append streaming content
    process.stdout.write(data.content);
  } else if (data.type === 'complete') {
    console.log('\nMessage complete');
  } else if (data.type === 'error') {
    console.error('Error:', data.message);
  }
};

ws.onerror = (error) => {
  console.error('WebSocket error:', error);
};

ws.onclose = () => {
  console.log('Disconnected');
};
```

## Error Codes

| Code | Description |
|------|-------------|
| `SESSION_NOT_FOUND` | Session ID does not exist |
| `INVALID_MESSAGE` | Message format invalid |
| `RATE_LIMITED` | Too many requests |
| `CONNECTION_LIMIT` | Max concurrent connections reached |
| `PROCESSING_ERROR` | Error generating response |
