---
sidebar_position: 5
---

# Action Services API

REST API reference for the Action Services that perform operations on external systems.

## Overview

The Action Services are lightweight microservices that enable the My Day intelligence dashboard to perform actions on activities:

- **Email Sender** (Port 8010) - Send emails via Gmail/Zoho
- **Message Sender** (Port 8011) - Send Slack messages
- **Task Updater** (Port 8012) - Update ClickUp tasks
- **Meeting Scheduler** (Port 8013) - Schedule Zoom meetings and add calendar events

All services communicate with external APIs through the MCP Gateway for unified OAuth management.

---

## Email Sender Service

**Base URL:** `http://localhost:8010`

### Send Email

Send an email via Gmail or Zoho.

```http
POST /api/email/send
```

**Request Body:**

```json
{
  "user_id": "user@example.com",
  "to": ["recipient@example.com"],
  "subject": "Email subject",
  "body": "Email body content",
  "cc": [],
  "bcc": [],
  "reply_to": "original_message_id",
  "source": "gmail",
  "metadata": {
    "type": "document_share",
    "document_id": "doc_123"
  }
}
```

**Parameters:**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `user_id` | string | Yes | User identifier |
| `to` | string[] | Yes | Recipient email addresses |
| `subject` | string | Yes | Email subject line |
| `body` | string | Yes | Email body content |
| `cc` | string[] | No | CC recipients |
| `bcc` | string[] | No | BCC recipients |
| `reply_to` | string | No | Message ID to reply to |
| `source` | string | No | Email service (gmail/zoho), default: gmail |
| `metadata` | object | No | Additional metadata for tracking |

**Success Response (200):**

```json
{
  "success": true,
  "message": "Email sent successfully via gmail",
  "data": {
    "message_id": "gmail_msg_abc123",
    "thread_id": "thread_xyz789"
  }
}
```

**Error Response (400):**

```json
{
  "success": false,
  "error": "Missing required field: to"
}
```

**Error Response (500):**

```json
{
  "success": false,
  "error": "Failed to send email via gmail",
  "details": "Connection timeout"
}
```

**Example:**

```bash
curl -X POST http://localhost:8010/api/email/send \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user@example.com",
    "to": ["colleague@company.com"],
    "subject": "Document shared: Q4 Report",
    "body": "Here is the Q4 report you requested.\n\nDocument: Q4_Report.pdf\nLink: https://drive.google.com/file/d/..."
  }'
```

---

## Message Sender Service

**Base URL:** `http://localhost:8011`

### Send Slack Message

Send a message to a Slack channel or user.

```http
POST /api/message/send
```

**Request Body:**

```json
{
  "user_id": "user@example.com",
  "channel": "C1234567890",
  "message": "Message content",
  "thread_ts": "1234567890.123456",
  "metadata": {
    "type": "document_share",
    "document_id": "doc_123"
  }
}
```

**Parameters:**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `user_id` | string | Yes | User identifier |
| `channel` | string | Yes | Channel ID, @username, or #channel-name |
| `message` | string | Yes | Message content (supports Slack markdown) |
| `thread_ts` | string | No | Thread timestamp to reply in thread |
| `metadata` | object | No | Additional metadata for tracking |

**Success Response (200):**

```json
{
  "success": true,
  "message": "Message sent successfully to Slack",
  "data": {
    "ts": "1234567890.123456",
    "channel": "C1234567890"
  }
}
```

**Example:**

```bash
curl -X POST http://localhost:8011/api/message/send \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user@example.com",
    "channel": "@john.doe",
    "message": "Check out this document:\n\n📄 *Q4 Report*\nhttps://drive.google.com/file/d/..."
  }'
```

---

## Task Updater Service

**Base URL:** `http://localhost:8012`

### Complete Task

Mark a task as complete in ClickUp.

```http
POST /api/tasks/complete
```

**Request Body:**

```json
{
  "user_id": "user@example.com",
  "task_id": "task_123",
  "status": "complete"
}
```

**Parameters:**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `user_id` | string | Yes | User identifier |
| `task_id` | string | Yes | ClickUp task ID |
| `status` | string | Yes | New status (usually "complete") |

**Success Response (200):**

```json
{
  "success": true,
  "message": "Task marked as complete",
  "data": {
    "task_id": "task_123",
    "status": "complete",
    "updated_at": "2026-01-06T16:30:00Z"
  }
}
```

**Example:**

```bash
curl -X POST http://localhost:8012/api/tasks/complete \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user@example.com",
    "task_id": "task_123",
    "status": "complete"
  }'
```

### Update Task

Update task details in ClickUp.

```http
POST /api/tasks/update
```

**Request Body:**

```json
{
  "user_id": "user@example.com",
  "task_id": "task_123",
  "name": "Updated task name",
  "description": "Updated description",
  "status": "in progress",
  "priority": 1,
  "due_date": "2026-01-10"
}
```

**Parameters:**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `user_id` | string | Yes | User identifier |
| `task_id` | string | Yes | ClickUp task ID |
| `name` | string | No | Task name |
| `description` | string | No | Task description |
| `status` | string | No | Task status |
| `priority` | number | No | Priority level (1-4) |
| `due_date` | string | No | Due date (YYYY-MM-DD) |

**Success Response (200):**

```json
{
  "success": true,
  "message": "Task updated successfully",
  "data": {
    "task_id": "task_123",
    "updated_fields": ["name", "status", "priority"]
  }
}
```

---

## Meeting Scheduler Service

**Base URL:** `http://localhost:8013`

### Schedule Meeting

Schedule a new Zoom meeting.

```http
POST /api/meeting/schedule
```

**Request Body:**

```json
{
  "user_id": "user@example.com",
  "title": "Project sync",
  "start_time": "2026-01-06T14:00:00Z",
  "duration_minutes": 30,
  "attendees": ["person1@example.com", "person2@example.com"],
  "description": "Discuss project progress",
  "agenda": "1. Review progress\n2. Next steps"
}
```

**Parameters:**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `user_id` | string | Yes | User identifier |
| `title` | string | Yes | Meeting title |
| `start_time` | string | Yes | Start time (ISO 8601 format) |
| `duration_minutes` | number | Yes | Duration in minutes |
| `attendees` | string[] | Yes | Attendee email addresses |
| `description` | string | No | Meeting description |
| `agenda` | string | No | Meeting agenda |

**Success Response (200):**

```json
{
  "success": true,
  "message": "Meeting scheduled successfully",
  "meeting": {
    "id": "123456789",
    "title": "Project sync",
    "start_time": "2026-01-06T14:00:00Z",
    "duration_minutes": 30,
    "join_url": "https://zoom.us/j/123456789",
    "host_email": "user@example.com",
    "attendees": ["person1@example.com", "person2@example.com"]
  }
}
```

**Example:**

```bash
curl -X POST http://localhost:8013/api/meeting/schedule \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user@example.com",
    "title": "Q4 Review",
    "start_time": "2026-01-06T14:00:00Z",
    "duration_minutes": 30,
    "attendees": ["mike@company.com", "sarah@company.com"],
    "description": "Quarterly business review",
    "agenda": "1. Q4 results\n2. Q1 planning"
  }'
```

### Add Events to Calendar (Bulk)

Add multiple events to Google Calendar.

```http
POST /api/calendar/bulk-add
```

**Request Body:**

```json
{
  "user_id": "user@example.com",
  "events": [
    {
      "title": "Work on Task 1",
      "start": "2026-01-06T09:00:00Z",
      "end": "2026-01-06T10:00:00Z",
      "description": "Complete feature implementation"
    },
    {
      "title": "Review PR #45",
      "start": "2026-01-06T14:00:00Z",
      "end": "2026-01-06T14:30:00Z",
      "description": "Code review for authentication PR"
    }
  ]
}
```

**Parameters:**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `user_id` | string | Yes | User identifier |
| `events` | object[] | Yes | Array of calendar events |
| `events[].title` | string | Yes | Event title |
| `events[].start` | string | Yes | Start time (ISO 8601) |
| `events[].end` | string | Yes | End time (ISO 8601) |
| `events[].description` | string | No | Event description |

**Success Response (200):**

```json
{
  "success": true,
  "message": "Added 2 events to calendar",
  "data": {
    "events_added": 2,
    "event_ids": ["evt_123", "evt_124"]
  }
}
```

**Example:**

```bash
curl -X POST http://localhost:8013/api/calendar/bulk-add \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user@example.com",
    "events": [
      {
        "title": "Implement authentication",
        "start": "2026-01-06T09:00:00Z",
        "end": "2026-01-06T11:00:00Z",
        "description": "Add OAuth2 flow"
      }
    ]
  }'
```

---

## Health Checks

All services provide health check endpoints:

```http
GET /health
```

**Example:**

```bash
curl http://localhost:8010/health  # Email sender
curl http://localhost:8011/health  # Message sender
curl http://localhost:8012/health  # Task updater
curl http://localhost:8013/health  # Meeting scheduler
```

**Response:**

```json
{
  "status": "healthy",
  "service": "email-sender",
  "version": "1.0.0"
}
```

---

## Integration with My Day

These action services are invoked from the **My Day** intelligence dashboard when users:

1. **Share a document** - Sends via email (port 8010) or Slack (port 8011)
2. **Complete a task** - Updates status in ClickUp (port 8012)
3. **Schedule work** - Adds events to calendar (port 8013)
4. **Reply to email** - Sends email via Gmail (port 8010)
5. **Send message** - Posts to Slack (port 8011)
6. **Schedule meeting** - Creates Zoom meeting (port 8013)

All actions are triggered from the UI components:
- [ActionableMyDay.tsx](apps/ui/app/components/intelligence/ActionableMyDay.tsx) - Main dashboard
- [SmartActivityCard.tsx](apps/ui/app/components/intelligence/SmartActivityCard.tsx) - Individual activity cards
- [ShareDocumentModal.tsx](apps/ui/app/components/intelligence/ShareDocumentModal.tsx) - Document sharing dialog

---

## Environment Variables

All action services require:

```env
MCP_GATEWAY_URL=http://localhost:8005
```

The MCP Gateway handles OAuth connections to:
- Gmail API (via `gmail-mcp` server)
- Slack API (via `slack-mcp` server)
- ClickUp API (via `clickup-mcp` server)
- Zoom API (via `zoom-mcp` server)
- Google Calendar API (via `google-calendar-mcp` server)

---

## Error Handling

All services follow a consistent error response format:

```json
{
  "success": false,
  "error": "Error message describing what went wrong",
  "details": "Optional additional details"
}
```

Common HTTP status codes:
- `200` - Success
- `400` - Bad request (missing/invalid parameters)
- `401` - Unauthorized (OAuth token expired)
- `403` - Forbidden (insufficient permissions)
- `500` - Server error (external API failure)

---

## Rate Limiting

Each service respects the rate limits of the underlying external APIs:

- **Gmail API**: 250 quota units/user/second
- **Slack API**: Tier-based (typically 50+ req/min)
- **ClickUp API**: 100 requests/minute
- **Zoom API**: Rate limit depends on plan

The services will return `429 Too Many Requests` if limits are exceeded.

---

## Testing

Start all services in development mode:

```bash
pnpm dev:all
```

Or start individual services:

```bash
cd services/email-sender
python main.py

cd services/message-sender
python main.py

cd services/task-updater
python main.py

cd services/meeting-scheduler
python main.py
```

Test endpoints using curl or the My Day UI at http://localhost:3000

---

## Next Steps

- [Daily Briefing API](/docs/api/daily-briefing) - Activity data and insights
- [My Day Feature Guide](/docs/features/my-day) - User-facing feature documentation
- [MCP Integrations](/docs/mcp/overview) - OAuth and external API setup

---

**Last Updated:** January 6, 2026
