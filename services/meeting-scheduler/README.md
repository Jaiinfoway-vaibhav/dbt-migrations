# Meeting Scheduler Service

Schedules Zoom meetings via MCP Gateway.

## Port
8013

## Endpoints

### POST /api/meeting/schedule
Schedule a Zoom meeting.

**Request Body:**
```json
{
  "user_id": "user@example.com",
  "title": "Project sync",
  "start_time": "2026-01-06T14:00:00Z",
  "duration_minutes": 30,
  "attendees": ["person1@example.com", "person2@example.com"],
  "description": "Discuss project progress",
  "agenda": "1. Review progress 2. Next steps"
}
```

**Response:**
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
    "attendees": ["person1@example.com"]
  }
}
```

### POST /api/calendar/bulk-add
Add multiple events to calendar.

**Request Body:**
```json
{
  "user_id": "user@example.com",
  "events": [
    {
      "title": "Task 1",
      "start": "2026-01-06T09:00:00Z",
      "end": "2026-01-06T10:00:00Z",
      "description": "Work on task 1"
    }
  ]
}
```

**Response:**
```json
{
  "success": true,
  "message": "Added 1 events to calendar"
}
```

## How to Run

```bash
cd services/meeting-scheduler
python -m pip install -r requirements.txt
python main.py
```

Service will be available at http://localhost:8013

## Environment Variables

- `MCP_GATEWAY_URL`: URL of MCP Gateway (default: http://localhost:8003)
