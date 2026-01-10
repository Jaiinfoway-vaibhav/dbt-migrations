---
sidebar_position: 6
---

# Communication Service API

The Communication Service is a unified API for managing email, messaging, calendar events, and task updates across multiple platforms.

## Base URL

```
http://localhost:8010
```

## Overview

The Communication Service provides a single interface for:
- **Email Management**: Send, read, and search emails (Gmail, Zoho Mail)
- **Messaging**: Send and manage chat messages (Slack, Microsoft Teams)
- **Calendar**: Create and manage calendar events (Google Calendar, Outlook)
- **Task Management**: Update and track tasks (ClickUp, Jira, GitHub Issues)

All operations are integrated with MCP servers and use Nango for OAuth authentication.

## Authentication

All endpoints require valid authentication. User credentials are managed through Nango OAuth connections.

## Endpoints

### Health Check

Check service health and status.

```http
GET /health
```

**Response:**
```json
{
  "status": "healthy",
  "service": "communication",
  "version": "1.0.0",
  "features": ["email", "messaging", "calendar", "tasks"]
}
```

---

## Email Management

### Send Email

Send an email through connected email service.

```http
POST /api/email/send
```

**Request Body:**
```json
{
  "user_id": "user@example.com",
  "to": ["recipient@example.com"],
  "cc": ["cc@example.com"],
  "bcc": ["bcc@example.com"],
  "subject": "Project Update",
  "body": "Here's the latest update on the project...",
  "html": "<p>Here's the latest update on the project...</p>",
  "attachments": [
    {
      "filename": "report.pdf",
      "content": "base64_encoded_content",
      "content_type": "application/pdf"
    }
  ],
  "source": "gmail"
}
```

**Response:**
```json
{
  "success": true,
  "message_id": "msg_abc123",
  "thread_id": "thread_xyz789",
  "timestamp": "2026-01-10T10:30:00Z"
}
```

---

### Read Emails

Retrieve emails from connected account.

```http
GET /api/email/list
```

**Query Parameters:**
- `user_id` (required): User email
- `source` (required): Email provider (gmail, zoho)
- `limit` (optional): Max emails to retrieve (default: 50)
- `after_date` (optional): Emails after this date (ISO 8601)
- `unread_only` (optional): Only unread emails (boolean)

**Response:**
```json
{
  "success": true,
  "emails": [
    {
      "id": "msg_123",
      "thread_id": "thread_456",
      "from": "sender@example.com",
      "to": ["user@example.com"],
      "subject": "Meeting tomorrow",
      "snippet": "Just confirming our meeting tomorrow at 2pm...",
      "date": "2026-01-10T09:00:00Z",
      "unread": true,
      "labels": ["INBOX", "IMPORTANT"]
    }
  ],
  "total": 1,
  "has_more": false
}
```

---

### Search Emails

Search emails with query filters.

```http
POST /api/email/search
```

**Request Body:**
```json
{
  "user_id": "user@example.com",
  "source": "gmail",
  "query": "from:client@example.com subject:invoice",
  "max_results": 100
}
```

**Response:**
```json
{
  "success": true,
  "results": [
    {
      "id": "msg_789",
      "subject": "Invoice for December",
      "from": "client@example.com",
      "date": "2026-01-05T14:00:00Z",
      "snippet": "Please find attached the invoice..."
    }
  ],
  "total_results": 1
}
```

---

### Mark Email as Read

Mark an email as read.

```http
POST /api/email/mark-read
```

**Request Body:**
```json
{
  "user_id": "user@example.com",
  "source": "gmail",
  "message_id": "msg_123"
}
```

**Response:**
```json
{
  "success": true,
  "message": "Email marked as read"
}
```

---

## Messaging

### Send Message

Send a chat message through connected messaging platform.

```http
POST /api/message/send
```

**Request Body:**
```json
{
  "user_id": "user@example.com",
  "platform": "slack",
  "channel": "general",
  "text": "Hello team! Here's today's update...",
  "thread_ts": "1234567890.123456",
  "attachments": [
    {
      "fallback": "Chart showing Q1 metrics",
      "title": "Q1 Performance",
      "image_url": "https://example.com/chart.png"
    }
  ]
}
```

**Response:**
```json
{
  "success": true,
  "message_id": "slack_msg_123",
  "channel": "general",
  "timestamp": "1641801600.123456"
}
```

---

### List Messages

Retrieve messages from a channel.

```http
GET /api/message/list
```

**Query Parameters:**
- `user_id` (required): User email
- `platform` (required): Messaging platform (slack, teams)
- `channel` (required): Channel ID or name
- `limit` (optional): Max messages (default: 50)
- `since` (optional): Messages since timestamp

**Response:**
```json
{
  "success": true,
  "messages": [
    {
      "id": "msg_123",
      "channel": "general",
      "user": "john@example.com",
      "text": "Great work on the release!",
      "timestamp": "1641801600.123456",
      "thread_ts": null,
      "reactions": [
        {"emoji": "thumbsup", "count": 3}
      ]
    }
  ],
  "total": 1
}
```

---

### Reply to Thread

Reply to a message thread.

```http
POST /api/message/reply
```

**Request Body:**
```json
{
  "user_id": "user@example.com",
  "platform": "slack",
  "channel": "general",
  "thread_ts": "1641801600.123456",
  "text": "Thanks for the update!"
}
```

**Response:**
```json
{
  "success": true,
  "message_id": "msg_456",
  "thread_ts": "1641801600.123456"
}
```

---

## Calendar Management

### Create Event

Create a calendar event.

```http
POST /api/calendar/create
```

**Request Body:**
```json
{
  "user_id": "user@example.com",
  "provider": "google",
  "summary": "Team Standup",
  "description": "Daily standup meeting",
  "start_time": "2026-01-11T10:00:00Z",
  "end_time": "2026-01-11T10:30:00Z",
  "attendees": [
    "john@example.com",
    "jane@example.com"
  ],
  "location": "Zoom Meeting Room",
  "recurrence": "RRULE:FREQ=DAILY;BYDAY=MO,TU,WE,TH,FR"
}
```

**Response:**
```json
{
  "success": true,
  "event_id": "evt_abc123",
  "html_link": "https://calendar.google.com/event?eid=...",
  "hangout_link": "https://meet.google.com/abc-defg-hij"
}
```

---

### List Events

Retrieve calendar events.

```http
GET /api/calendar/events
```

**Query Parameters:**
- `user_id` (required): User email
- `provider` (required): Calendar provider (google, outlook)
- `time_min` (optional): Events after this time (ISO 8601)
- `time_max` (optional): Events before this time (ISO 8601)
- `limit` (optional): Max events (default: 50)

**Response:**
```json
{
  "success": true,
  "events": [
    {
      "id": "evt_123",
      "summary": "Team Standup",
      "start": "2026-01-11T10:00:00Z",
      "end": "2026-01-11T10:30:00Z",
      "attendees": ["john@example.com", "jane@example.com"],
      "location": "Zoom Meeting Room",
      "status": "confirmed"
    }
  ],
  "total": 1
}
```

---

### Update Event

Update an existing calendar event.

```http
PUT /api/calendar/update
```

**Request Body:**
```json
{
  "user_id": "user@example.com",
  "provider": "google",
  "event_id": "evt_abc123",
  "summary": "Team Standup (Updated)",
  "start_time": "2026-01-11T10:30:00Z",
  "end_time": "2026-01-11T11:00:00Z"
}
```

**Response:**
```json
{
  "success": true,
  "event_id": "evt_abc123",
  "updated_fields": ["summary", "start_time", "end_time"]
}
```

---

### Delete Event

Delete a calendar event.

```http
DELETE /api/calendar/delete
```

**Request Body:**
```json
{
  "user_id": "user@example.com",
  "provider": "google",
  "event_id": "evt_abc123"
}
```

**Response:**
```json
{
  "success": true,
  "message": "Event deleted successfully"
}
```

---

## Task Management

### Update Task Status

Update task status in connected task management platform.

```http
POST /api/tasks/update
```

**Request Body:**
```json
{
  "user_id": "user@example.com",
  "platform": "clickup",
  "task_id": "task_123",
  "status": "in_progress",
  "assignee": "john@example.com",
  "priority": "high",
  "due_date": "2026-01-15"
}
```

**Response:**
```json
{
  "success": true,
  "task_id": "task_123",
  "updated_fields": ["status", "assignee", "priority", "due_date"]
}
```

---

### Complete Task

Mark a task as completed.

```http
POST /api/tasks/complete
```

**Request Body:**
```json
{
  "user_id": "user@example.com",
  "platform": "jira",
  "task_id": "PROJ-123"
}
```

**Response:**
```json
{
  "success": true,
  "task_id": "PROJ-123",
  "status": "completed",
  "completed_at": "2026-01-10T15:30:00Z"
}
```

---

### Create Task

Create a new task.

```http
POST /api/tasks/create
```

**Request Body:**
```json
{
  "user_id": "user@example.com",
  "platform": "clickup",
  "list_id": "list_456",
  "name": "Implement new feature",
  "description": "Add user authentication to the platform",
  "assignees": ["john@example.com"],
  "priority": "high",
  "due_date": "2026-01-20",
  "tags": ["feature", "authentication"]
}
```

**Response:**
```json
{
  "success": true,
  "task_id": "task_789",
  "url": "https://app.clickup.com/t/task_789"
}
```

---

### List Tasks

Retrieve tasks from platform.

```http
GET /api/tasks/list
```

**Query Parameters:**
- `user_id` (required): User email
- `platform` (required): Task platform (clickup, jira, github)
- `status` (optional): Filter by status
- `assignee` (optional): Filter by assignee
- `limit` (optional): Max tasks (default: 100)

**Response:**
```json
{
  "success": true,
  "tasks": [
    {
      "id": "task_123",
      "name": "Implement authentication",
      "status": "in_progress",
      "assignee": "john@example.com",
      "priority": "high",
      "due_date": "2026-01-15",
      "created_at": "2026-01-05T10:00:00Z",
      "url": "https://app.clickup.com/t/task_123"
    }
  ],
  "total": 1
}
```

---

## Supported Platforms

### Email
- **Gmail**: Full email management
- **Zoho Mail**: Full email management

### Messaging
- **Slack**: Channels, DMs, threads, reactions
- **Microsoft Teams**: Channels, chats, mentions

### Calendar
- **Google Calendar**: Events, recurring events, attendees
- **Outlook Calendar**: Events, meetings, resources

### Tasks
- **ClickUp**: Tasks, lists, spaces, priorities
- **Jira**: Issues, projects, sprints, workflows
- **GitHub Issues**: Issues, pull requests, labels

## Error Responses

### 400 Bad Request
```json
{
  "error": "Missing required field",
  "field": "user_id"
}
```

### 401 Unauthorized
```json
{
  "error": "OAuth connection not found",
  "platform": "gmail",
  "message": "Please connect your Gmail account in Settings"
}
```

### 404 Not Found
```json
{
  "error": "Resource not found",
  "resource_type": "email",
  "resource_id": "msg_123"
}
```

### 500 Internal Server Error
```json
{
  "error": "Platform API error",
  "platform": "slack",
  "details": "Channel not found"
}
```

## Rate Limits

- **Email Operations**: 100 requests/minute
- **Messaging**: 200 requests/minute
- **Calendar**: 100 requests/minute
- **Tasks**: 200 requests/minute

## Best Practices

1. **OAuth Setup**: Ensure users have connected accounts via Settings → Integrations
2. **Error Handling**: Always handle OAuth expiration and reconnection
3. **Batch Operations**: Use batch endpoints when available
4. **Rate Limiting**: Implement exponential backoff for rate limit errors
5. **Webhooks**: Use platform webhooks for real-time updates instead of polling

## Code Examples

### Python

```python
import httpx

async def send_email(user_id: str, to: list[str], subject: str, body: str):
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "http://localhost:8010/api/email/send",
            json={
                "user_id": user_id,
                "to": to,
                "subject": subject,
                "body": body,
                "source": "gmail"
            }
        )
        return response.json()

# Usage
result = await send_email(
    "user@example.com",
    ["recipient@example.com"],
    "Project Update",
    "Here's the latest update..."
)
```

### TypeScript

```typescript
async function sendSlackMessage(userId: string, channel: string, text: string) {
  const response = await fetch('http://localhost:8010/api/message/send', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      user_id: userId,
      platform: 'slack',
      channel,
      text
    })
  });
  return await response.json();
}

// Usage
await sendSlackMessage('user@example.com', 'general', 'Hello team!');
```

## See Also

- [MCP Gateway API](./mcp-gateway) - MCP server integration
- [Daily Briefing API](./daily-briefing) - Activity aggregation
- [Nango OAuth Guide](../integrations/oauth) - OAuth setup
