# Message Sender Service

Sends Slack messages via MCP Gateway.

## Port
8011

## Endpoints

### POST /api/message/send
Send a Slack message.

**Request Body:**
```json
{
  "user_id": "user@example.com",
  "channel": "C1234567890",
  "text": "Message content",
  "thread_ts": "1234567890.123456"
}
```

**Response:**
```json
{
  "success": true,
  "message": "Message sent successfully to Slack",
  "data": {}
}
```

## How to Run

```bash
cd services/message-sender
python -m pip install -r requirements.txt
python main.py
```

Service will be available at http://localhost:8011

## Environment Variables

- `MCP_GATEWAY_URL`: URL of MCP Gateway (default: http://localhost:8003)
