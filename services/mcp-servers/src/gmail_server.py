"""Gmail MCP Server - Access Gmail via Nango OAuth."""

import json
import logging
import os
from datetime import datetime
from typing import Any

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .nango_client import get_connection_credentials

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Gmail MCP Server",
    description="MCP server for Gmail operations via Nango OAuth",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

GMAIL_API_BASE = "https://gmail.googleapis.com/gmail/v1"


# MCP Request/Response Models
class MCPRequest(BaseModel):
    jsonrpc: str = "2.0"
    id: str
    method: str
    params: dict[str, Any] = Field(default_factory=dict)


class MCPResponse(BaseModel):
    jsonrpc: str = "2.0"
    id: str
    result: dict[str, Any] | None = None
    error: dict[str, Any] | None = None


# Tool definitions
TOOLS = [
    {
        "name": "list_messages",
        "description": "List Gmail messages with optional filters",
        "inputSchema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                "query": {"type": "string", "description": "Gmail search query (e.g., 'is:unread from:example@gmail.com')"},
                "max_results": {"type": "integer", "description": "Maximum number of messages to return", "default": 10},
                "label_ids": {"type": "array", "items": {"type": "string"}, "description": "Filter by label IDs"},
            },
            "required": ["user_id"],
        },
    },
    {
        "name": "get_message",
        "description": "Get a specific Gmail message by ID",
        "inputSchema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                "message_id": {"type": "string", "description": "The Gmail message ID"},
                "format": {"type": "string", "enum": ["full", "metadata", "minimal"], "default": "full"},
            },
            "required": ["user_id", "message_id"],
        },
    },
    {
        "name": "search_emails",
        "description": "Search emails using Gmail query syntax",
        "inputSchema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                "query": {"type": "string", "description": "Gmail search query"},
                "max_results": {"type": "integer", "default": 20},
            },
            "required": ["user_id", "query"],
        },
    },
    {
        "name": "send_email",
        "description": "Send an email via Gmail",
        "inputSchema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                "to": {"type": "string", "description": "Recipient email address"},
                "subject": {"type": "string", "description": "Email subject"},
                "body": {"type": "string", "description": "Email body (plain text or HTML)"},
                "cc": {"type": "string", "description": "CC recipients (comma-separated)"},
                "bcc": {"type": "string", "description": "BCC recipients (comma-separated)"},
            },
            "required": ["user_id", "to", "subject", "body"],
        },
    },
    {
        "name": "get_labels",
        "description": "Get all Gmail labels",
        "inputSchema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "The user ID for Nango connection"},
            },
            "required": ["user_id"],
        },
    },
]


async def get_gmail_client(user_id: str, connection_id: str | None = None) -> httpx.AsyncClient | None:
    """
    Get an authenticated httpx client for Gmail API.
    
    Args:
        user_id: The user ID (required for backward compatibility)
        connection_id: Optional specific Nango connection ID (for agent isolation)
    """
    # Provider key in Nango is "google-mail" not "google"
    credentials = await get_connection_credentials("google-mail", user_id, connection_id=connection_id)
    if not credentials or not credentials.get("access_token"):
        return None

    return httpx.AsyncClient(
        base_url=GMAIL_API_BASE,
        headers={"Authorization": f"Bearer {credentials['access_token']}"},
        timeout=30.0,
    )


async def list_messages(
    user_id: str,
    query: str | None = None,
    max_results: int = 10,
    label_ids: list[str] | None = None,
    _connection_id: str | None = None,  # Extracted from _meta for agent isolation
) -> dict[str, Any]:
    """List Gmail messages."""
    client = await get_gmail_client(user_id, connection_id=_connection_id)
    if not client:
        return {"error": "Not authenticated with Google. Please connect your Google account."}

    try:
        params = {"maxResults": max_results}
        if query:
            params["q"] = query
        if label_ids:
            params["labelIds"] = label_ids

        async with client:
            response = await client.get("/users/me/messages", params=params)
            response.raise_for_status()
            data = response.json()

            messages = []
            for msg in data.get("messages", [])[:max_results]:
                # Fetch message details
                msg_response = await client.get(
                    f"/users/me/messages/{msg['id']}",
                    params={"format": "metadata", "metadataHeaders": ["From", "Subject", "Date"]},
                )
                if msg_response.status_code == 200:
                    msg_data = msg_response.json()
                    headers = {h["name"]: h["value"] for h in msg_data.get("payload", {}).get("headers", [])}
                    messages.append({
                        "id": msg["id"],
                        "threadId": msg.get("threadId"),
                        "from": headers.get("From", "Unknown"),
                        "subject": headers.get("Subject", "(No Subject)"),
                        "date": headers.get("Date", ""),
                        "snippet": msg_data.get("snippet", ""),
                    })

            return {
                "messages": messages,
                "total": len(messages),
                "nextPageToken": data.get("nextPageToken"),
            }

    except httpx.HTTPStatusError as e:
        logger.error(f"Gmail API error: {e.response.status_code}")
        return {"error": f"Gmail API error: {e.response.status_code}"}
    except Exception as e:
        logger.exception("Error listing Gmail messages")
        return {"error": str(e)}


async def get_message(
    user_id: str,
    message_id: str,
    format: str = "full",
    _connection_id: str | None = None,  # Extracted from _meta for agent isolation
) -> dict[str, Any]:
    """Get a specific Gmail message."""
    client = await get_gmail_client(user_id, connection_id=_connection_id)
    if not client:
        return {"error": "Not authenticated with Google. Please connect your Google account."}

    try:
        async with client:
            response = await client.get(
                f"/users/me/messages/{message_id}",
                params={"format": format},
            )
            response.raise_for_status()
            data = response.json()

            headers = {h["name"]: h["value"] for h in data.get("payload", {}).get("headers", [])}

            # Extract body
            body = ""
            payload = data.get("payload", {})
            if "body" in payload and payload["body"].get("data"):
                import base64
                body = base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8")
            elif "parts" in payload:
                for part in payload["parts"]:
                    if part.get("mimeType") == "text/plain" and part.get("body", {}).get("data"):
                        import base64
                        body = base64.urlsafe_b64decode(part["body"]["data"]).decode("utf-8")
                        break

            return {
                "id": data["id"],
                "threadId": data.get("threadId"),
                "from": headers.get("From", "Unknown"),
                "to": headers.get("To", ""),
                "subject": headers.get("Subject", "(No Subject)"),
                "date": headers.get("Date", ""),
                "body": body,
                "snippet": data.get("snippet", ""),
                "labelIds": data.get("labelIds", []),
            }

    except httpx.HTTPStatusError as e:
        return {"error": f"Gmail API error: {e.response.status_code}"}
    except Exception as e:
        logger.exception("Error getting Gmail message")
        return {"error": str(e)}


async def search_emails(
    user_id: str,
    query: str,
    max_results: int = 20,
    _connection_id: str | None = None,  # Extracted from _meta for agent isolation
) -> dict[str, Any]:
    """Search emails using Gmail query syntax."""
    return await list_messages(user_id, query=query, max_results=max_results, _connection_id=_connection_id)


async def send_email(
    user_id: str,
    to: str,
    subject: str,
    body: str,
    cc: str | None = None,
    bcc: str | None = None,
    _connection_id: str | None = None,  # Extracted from _meta for agent isolation
) -> dict[str, Any]:
    """Send an email via Gmail."""
    client = await get_gmail_client(user_id, connection_id=_connection_id)
    if not client:
        return {"error": "Not authenticated with Google. Please connect your Google account."}

    try:
        import base64
        from email.mime.text import MIMEText

        message = MIMEText(body)
        message["to"] = to
        message["subject"] = subject
        if cc:
            message["cc"] = cc
        if bcc:
            message["bcc"] = bcc

        raw = base64.urlsafe_b64encode(message.as_bytes()).decode("utf-8")

        async with client:
            response = await client.post(
                "/users/me/messages/send",
                json={"raw": raw},
            )
            response.raise_for_status()
            data = response.json()

            return {
                "success": True,
                "messageId": data.get("id"),
                "threadId": data.get("threadId"),
            }

    except httpx.HTTPStatusError as e:
        return {"error": f"Gmail API error: {e.response.status_code}"}
    except Exception as e:
        logger.exception("Error sending email")
        return {"error": str(e)}


async def get_labels(
    user_id: str,
    _connection_id: str | None = None,  # Extracted from _meta for agent isolation
) -> dict[str, Any]:
    """Get all Gmail labels."""
    client = await get_gmail_client(user_id, connection_id=_connection_id)
    if not client:
        return {"error": "Not authenticated with Google. Please connect your Google account."}

    try:
        async with client:
            response = await client.get("/users/me/labels")
            response.raise_for_status()
            data = response.json()

            return {
                "labels": [
                    {
                        "id": label["id"],
                        "name": label["name"],
                        "type": label.get("type", "user"),
                    }
                    for label in data.get("labels", [])
                ]
            }

    except httpx.HTTPStatusError as e:
        return {"error": f"Gmail API error: {e.response.status_code}"}
    except Exception as e:
        logger.exception("Error getting Gmail labels")
        return {"error": str(e)}


# Tool handler mapping
TOOL_HANDLERS = {
    "list_messages": list_messages,
    "get_message": get_message,
    "search_emails": search_emails,
    "send_email": send_email,
    "get_labels": get_labels,
}


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "gmail-mcp",
        "timestamp": datetime.utcnow().isoformat(),
    }


@app.post("/mcp")
async def handle_mcp(request: MCPRequest) -> MCPResponse:
    """Handle MCP protocol requests."""
    try:
        if request.method == "tools/list":
            return MCPResponse(
                id=request.id,
                result={"tools": TOOLS},
            )

        elif request.method == "tools/call":
            tool_name = request.params.get("name")
            arguments = request.params.get("arguments", {})
            meta = request.params.get("_meta", {})

            logger.info(f"📧 [Gmail MCP] Received tool call: {tool_name}")
            logger.info(f"   📋 Raw arguments from request: {arguments}")
            logger.info(f"   🔍 Arguments type: {type(arguments)}")
            logger.info(f"   🔍 Arguments keys: {list(arguments.keys()) if isinstance(arguments, dict) else 'Not a dict'}")
            
            # Extract connection_id from meta for agent isolation
            connection_id = meta.get("connection_id")
            if connection_id:
                # Add connection_id to arguments so tool handlers can use it
                arguments["_connection_id"] = connection_id
                logger.info(f"   🔐 Added connection_id to arguments: {connection_id}")

            # Clean arguments - remove any invalid keys
            # Sometimes 'kwargs' might be passed as a key if there's confusion
            if isinstance(arguments, dict):
                cleaned_arguments = {k: v for k, v in arguments.items() if k != "kwargs"}
                if "kwargs" in arguments:
                    logger.warning(f"   ⚠️  Removed invalid 'kwargs' key from arguments")
                    arguments = cleaned_arguments
            else:
                logger.error(f"   ❌ Arguments is not a dict! Type: {type(arguments)}, Value: {arguments}")
                return MCPResponse(
                    id=request.id,
                    error={"code": -32602, "message": f"Invalid arguments type: {type(arguments)}"},
                )

            if tool_name not in TOOL_HANDLERS:
                logger.error(f"   ❌ Tool not found: {tool_name}")
                logger.info(f"   📋 Available tools: {list(TOOL_HANDLERS.keys())}")
                return MCPResponse(
                    id=request.id,
                    error={"code": -32601, "message": f"Tool not found: {tool_name}"},
                )

            handler = TOOL_HANDLERS[tool_name]
            logger.info(f"   🔧 Calling handler: {handler.__name__}")
            logger.info(f"   📦 Final arguments to pass: {arguments}")
            
            try:
                result = await handler(**arguments)
                logger.info(f"   ✅ Handler returned successfully")
                return MCPResponse(
                    id=request.id,
                    result={"content": [{"type": "text", "text": json.dumps(result, indent=2)}]},
                )
            except TypeError as e:
                logger.error(f"   ❌ TypeError calling handler: {e}")
                logger.error(f"   📋 Handler signature: {handler.__name__}")
                import inspect
                sig = inspect.signature(handler)
                logger.error(f"   📋 Handler parameters: {list(sig.parameters.keys())}")
                logger.error(f"   📋 Arguments passed: {list(arguments.keys())}")
                logger.error(f"   📋 Arguments values: {arguments}")
                return MCPResponse(
                    id=request.id,
                    error={"code": -32602, "message": f"Invalid arguments: {str(e)}"},
                )

        else:
            return MCPResponse(
                id=request.id,
                error={"code": -32601, "message": f"Method not found: {request.method}"},
            )

    except Exception as e:
        logger.exception("MCP request error")
        return MCPResponse(
            id=request.id,
            error={"code": -32603, "message": str(e)},
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 8014)))
