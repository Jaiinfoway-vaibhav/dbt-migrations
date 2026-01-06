# Email Sender Service

Sends emails via Gmail and Zoho APIs through MCP Gateway.

## Port
8010

## Endpoints

### POST /api/email/send
Send an email via Gmail or Zoho.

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
  "source": "gmail"
}
```

**Response:**
```json
{
  "success": true,
  "message": "Email sent successfully via gmail",
  "data": {}
}
```

## How to Run

```bash
cd services/email-sender
python -m pip install -r requirements.txt
python main.py
```

Service will be available at http://localhost:8010

## Environment Variables

- `MCP_GATEWAY_URL`: URL of MCP Gateway (default: http://localhost:8003)
