# Task Updater Service

Updates ClickUp tasks via MCP Gateway.

## Port
8012

## Endpoints

### POST /api/tasks/complete
Mark a task as complete.

**Request Body:**
```json
{
  "user_id": "user@example.com",
  "task_id": "task_123",
  "status": "complete"
}
```

**Response:**
```json
{
  "success": true,
  "message": "Task marked as complete",
  "data": {}
}
```

### POST /api/tasks/update
Update task details.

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

**Response:**
```json
{
  "success": true,
  "message": "Task updated successfully",
  "data": {}
}
```

## How to Run

```bash
cd services/task-updater
python -m pip install -r requirements.txt
python main.py
```

Service will be available at http://localhost:8012

## Environment Variables

- `MCP_GATEWAY_URL`: URL of MCP Gateway (default: http://localhost:8003)
