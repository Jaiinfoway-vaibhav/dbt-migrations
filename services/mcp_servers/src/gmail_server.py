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
        "description": "List Gmail messages with optional filters. All parameters are OPTIONAL except 'user_id' which is auto-provided by the system. Use 'query' for search filters (e.g., 'is:unread from:example@gmail.com'), 'max_results' to limit count (default: 10), 'label_ids' to filter by labels.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "[AUTO-PROVIDED] User ID - automatically handled by the system, do not specify"},
                "query": {"type": "string", "description": "OPTIONAL: Gmail search query (e.g., 'is:unread from:example@gmail.com')"},
                "max_results": {"type": "integer", "description": "OPTIONAL: Maximum number of messages to return (default: 10)"},
                "label_ids": {"type": "array", "items": {"type": "string"}, "description": "OPTIONAL: Filter by label IDs"},
            },
            "required": [],
        },
    },
    {
        "name": "get_message",
        "description": "Get a specific Gmail message by ID. REQUIRED: 'message_id' (the Gmail message ID). OPTIONAL: 'format' ('full', 'metadata', or 'minimal', default: 'full'). Note: 'user_id' is automatically provided by the system.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "[AUTO-PROVIDED] User ID - automatically handled by the system, do not specify"},
                "message_id": {"type": "string", "description": "REQUIRED: The Gmail message ID"},
                "format": {"type": "string", "enum": ["full", "metadata", "minimal"], "default": "full", "description": "OPTIONAL: Message format ('full', 'metadata', or 'minimal', default: 'full')"},
            },
            "required": ["message_id"],
        },
    },
    {
        "name": "search_emails",
        "description": "Search emails using Gmail query syntax. REQUIRED: 'query' parameter with Gmail search syntax (e.g., 'after:2026/01/09', 'newer_than:15m', 'is:unread from:sender@example.com'). OPTIONAL: 'max_results' (default: 20). Note: 'user_id' is automatically provided by the system.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "[AUTO-PROVIDED] User ID - automatically handled by the system, do not specify"},
                "query": {"type": "string", "description": "REQUIRED: Gmail search query. Examples: 'after:2026/01/09', 'newer_than:15m', 'is:unread', 'from:sender@example.com'"},
                "max_results": {"type": "integer", "default": 20, "description": "OPTIONAL: Maximum results to return (default: 20)"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "send_email",
        "description": "Send an email via Gmail. REQUIRED: 'to' (recipient email address), 'subject' (email subject line), 'body' (email body in plain text or HTML). OPTIONAL: 'cc', 'bcc' (comma-separated email addresses). Note: 'user_id' is automatically provided by the system.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "[AUTO-PROVIDED] User ID - automatically handled by the system, do not specify"},
                "to": {"type": "string", "description": "REQUIRED: Recipient email address"},
                "subject": {"type": "string", "description": "REQUIRED: Email subject line"},
                "body": {"type": "string", "description": "REQUIRED: Email body (plain text or HTML)"},
                "cc": {"type": "string", "description": "OPTIONAL: CC recipients (comma-separated email addresses)"},
                "bcc": {"type": "string", "description": "OPTIONAL: BCC recipients (comma-separated email addresses)"},
            },
            "required": ["to", "subject", "body"],
        },
    },
    {
        "name": "get_labels",
        "description": "Get all Gmail labels. No parameters required - all parameters are automatically handled by the system.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "[AUTO-PROVIDED] User ID - automatically handled by the system, do not specify"},
            },
            "required": [],
        },
    },
    {
        "name": "reply_to_email",
        "description": "Reply to a specific Gmail message. REQUIRED: 'message_id' (the Gmail message ID to reply to), 'body' (reply body in plain text or HTML). OPTIONAL: 'cc', 'bcc' (comma-separated email addresses). Note: 'user_id' is automatically provided by the system.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "[AUTO-PROVIDED] User ID - automatically handled by the system, do not specify"},
                "message_id": {"type": "string", "description": "REQUIRED: The Gmail message ID to reply to"},
                "body": {"type": "string", "description": "REQUIRED: Reply body (plain text or HTML)"},
                "cc": {"type": "string", "description": "OPTIONAL: CC recipients (comma-separated email addresses)"},
                "bcc": {"type": "string", "description": "OPTIONAL: BCC recipients (comma-separated email addresses)"},
            },
            "required": ["message_id", "body"],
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
            
            # Check for errors and provide detailed error messages
            if response.status_code != 200:
                error_text = response.text
                error_json = None
                try:
                    error_json = response.json()
                except Exception:
                    pass
                
                logger.error("Gmail API error %s: %s", response.status_code, error_text)
                
                # Provide helpful error messages based on status code
                if response.status_code == 403:
                    error_detail = error_json.get("error", {}).get("message", "") if error_json else ""
                    if "insufficient permission" in error_detail.lower() or "scope" in error_detail.lower():
                        return {
                            "error": "Gmail API permission denied. The OAuth connection may not have the required 'gmail.send' scope. Please disconnect and reconnect your Gmail account with full permissions (including send email permission).",
                            "status_code": 403,
                            "details": error_detail or error_text,
                        }
                    else:
                        return {
                            "error": "Gmail API access denied (403). The OAuth connection may not have permission to send emails. Please disconnect and reconnect your Gmail account with full permissions.",
                            "status_code": 403,
                            "details": error_detail or error_text,
                        }
                elif response.status_code == 401:
                    return {
                        "error": "Gmail API authentication failed. The OAuth token may have expired. Please reconnect your Gmail account.",
                        "status_code": 401,
                    }
                else:
                    return {
                        "error": f"Gmail API error: {response.status_code}",
                        "status_code": response.status_code,
                        "details": error_json or error_text,
                    }
            
            # Success case
            data = response.json()

            return {
                "success": True,
                "messageId": data.get("id"),
                "threadId": data.get("threadId"),
            }

    except httpx.HTTPStatusError as e:
        error_text = e.response.text if hasattr(e.response, 'text') else str(e)
        error_json = None
        try:
            error_json = e.response.json()
        except Exception:
            pass
        
        logger.error("Gmail API HTTP error %s: %s", e.response.status_code, error_text)
        
        if e.response.status_code == 403:
            error_detail = error_json.get("error", {}).get("message", "") if error_json else ""
            error_reason = error_json.get("error", {}).get("errors", [{}])[0].get("reason", "") if error_json else ""
            
            if "insufficientPermissions" in error_detail or error_reason == "insufficientPermissions":
                return {
                    "error": "Gmail API permission denied: Missing 'gmail.send' scope. Your Gmail connection was created before the send email permission was added. Please disconnect your Gmail account and reconnect it to grant the new permissions.",
                    "status_code": 403,
                    "details": error_detail or error_text,
                    "action_required": "reconnect",
                    "scope_needed": "https://www.googleapis.com/auth/gmail.send",
                }
            return {
                "error": "Gmail API permission denied. Please check your OAuth connection and ensure it has the required permissions.",
                "status_code": 403,
                "details": error_detail or error_text,
            }
        return {
            "error": f"Gmail API error: {e.response.status_code}",
            "status_code": e.response.status_code,
            "details": error_json or error_text,
        }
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


async def reply_to_email(
    user_id: str,
    message_id: str,
    body: str,
    cc: str | None = None,
    bcc: str | None = None,
    _connection_id: str | None = None,  # Extracted from _meta for agent isolation
) -> dict[str, Any]:
    """Reply to a specific Gmail message."""
    client = await get_gmail_client(user_id, connection_id=_connection_id)
    if not client:
        return {"error": "Not authenticated with Google. Please connect your Google account."}

    try:
        # First, get the original message to extract thread ID and headers
        async with client:
            msg_response = await client.get(
                f"/users/me/messages/{message_id}",
                params={"format": "metadata", "metadataHeaders": ["From", "To", "Subject", "Message-ID"]},
            )
            msg_response.raise_for_status()
            msg_data = msg_response.json()
            
            headers = {h["name"]: h["value"] for h in msg_data.get("payload", {}).get("headers", [])}
            thread_id = msg_data.get("threadId")
            original_subject = headers.get("Subject", "")
            original_from = headers.get("From", "")
            original_message_id = headers.get("Message-ID", "")
            
            # Extract email address from "From" header (handle "Name <email@example.com>" format)
            import re
            from_match = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', original_from)
            reply_to_email = from_match.group(0) if from_match else original_from
            
            # Create reply subject (add "Re: " if not already present)
            reply_subject = original_subject
            if not reply_subject.startswith("Re:") and not reply_subject.startswith("RE:"):
                reply_subject = f"Re: {reply_subject}"
            
            # Build reply message with proper headers
            import base64
            from email.mime.text import MIMEText
            from email.utils import make_msgid
            
            message = MIMEText(body)
            message["to"] = reply_to_email
            message["subject"] = reply_subject
            message["In-Reply-To"] = original_message_id
            message["References"] = original_message_id
            
            if cc:
                message["cc"] = cc
            if bcc:
                message["bcc"] = bcc
            
            # If thread ID exists, include it in the send request
            raw = base64.urlsafe_b64encode(message.as_bytes()).decode("utf-8")
            
            send_payload = {"raw": raw}
            if thread_id:
                send_payload["threadId"] = thread_id
            
            response = await client.post(
                "/users/me/messages/send",
                json=send_payload,
            )
            response.raise_for_status()
            data = response.json()

            return {
                "success": True,
                "messageId": data.get("id"),
                "threadId": data.get("threadId", thread_id),
                "repliedTo": message_id,
            }

    except httpx.HTTPStatusError as e:
        logger.error(f"Gmail API error: {e.response.status_code} - {e.response.text}")
        return {"error": f"Gmail API error: {e.response.status_code}"}
    except Exception as e:
        logger.exception("Error replying to email")
        return {"error": str(e)}


# Tool handler mapping
TOOL_HANDLERS = {
    "list_messages": list_messages,
    "get_message": get_message,
    "search_emails": search_emails,
    "send_email": send_email,
    "get_labels": get_labels,
    "reply_to_email": reply_to_email,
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

            # Fallback: Extract user_id from connection_id if missing from arguments
            if "user_id" not in arguments and connection_id:
                try:
                    # Try to get user_id from connection metadata
                    credentials = await get_connection_credentials("google-mail", user_id="", connection_id=connection_id)
                    if credentials:
                        metadata = credentials.get("metadata", {})
                        if metadata:
                            end_user = metadata.get("end_user", {})
                            if end_user:
                                extracted_user_id = end_user.get("id")
                                if extracted_user_id:
                                    arguments["user_id"] = extracted_user_id
                                    logger.info(f"   ✅ Extracted user_id from connection_id: {extracted_user_id}")
                except Exception as e:
                    logger.warning(f"   ⚠️  Could not extract user_id from connection_id: {e}")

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
                error_msg = str(e)
                logger.error(f"   ❌ TypeError calling handler: {e}")
                
                # Inspect handler signature to identify missing parameters
                import inspect
                sig = inspect.signature(handler)
                required_params = [
                    p.name for p in sig.parameters.values()
                    if p.default == inspect.Parameter.empty and p.name not in ["_connection_id", "_meta"]
                ]
                provided_params = list(arguments.keys())
                missing_params = [p for p in required_params if p not in provided_params]
                
                if missing_params:
                    error_msg = (
                        f"Missing required parameter(s): {', '.join(missing_params)}. "
                        f"Provided parameters: {', '.join(provided_params) if provided_params else 'none'}. "
                        f"Please check the tool schema for required parameters."
                    )
                
                logger.error(f"   📋 Handler: {handler.__name__}")
                logger.error(f"   📋 Required parameters: {required_params}")
                logger.error(f"   📋 Provided parameters: {provided_params}")
                logger.error(f"   📋 Missing parameters: {missing_params}")
                
                # Trim error message to 5000 characters for MLflow compatibility
                full_error_message = f"Invalid arguments: {error_msg}"
                max_error_length = 5000
                if len(full_error_message) > max_error_length:
                    full_error_message = full_error_message[:max_error_length - 50] + f"\n... [TRUNCATED: original length was {len(f'Invalid arguments: {error_msg}')} chars, trimmed to {max_error_length}]"
                
                return MCPResponse(
                    id=request.id,
                    error={"code": -32602, "message": full_error_message},
                )

        else:
            return MCPResponse(
                id=request.id,
                error={"code": -32601, "message": f"Method not found: {request.method}"},
            )

    except Exception as e:
        logger.exception("MCP request error")
        # Trim error message to 5000 characters for MLflow compatibility
        error_message = str(e)
        max_error_length = 5000
        if len(error_message) > max_error_length:
            error_message = error_message[:max_error_length - 50] + f"\n... [TRUNCATED: original length was {len(str(e))} chars, trimmed to {max_error_length}]"
        return MCPResponse(
            id=request.id,
            error={"code": -32603, "message": error_message},
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 8014)))
