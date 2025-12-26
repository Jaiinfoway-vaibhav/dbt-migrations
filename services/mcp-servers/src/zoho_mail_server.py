"""Zoho Mail MCP Server - Access Zoho Mail via Nango OAuth."""

import os
import json
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .nango_client import get_connection_credentials

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Zoho Mail MCP Server",
    description="MCP server for Zoho Mail operations via Nango OAuth",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

ZOHO_MAIL_API_BASE = "https://mail.zoho.com/api"


# MCP Request/Response Models
class MCPRequest(BaseModel):
    jsonrpc: str = "2.0"
    id: str
    method: str
    params: Dict[str, Any] = Field(default_factory=dict)


class MCPResponse(BaseModel):
    jsonrpc: str = "2.0"
    id: str
    result: Optional[Dict[str, Any]] = None
    error: Optional[Dict[str, Any]] = None


# Tool definitions
TOOLS = [
    {
        "name": "list_messages",
        "description": "List Zoho Mail messages from inbox or specified folder",
        "inputSchema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                "folder_id": {"type": "string", "description": "Folder ID (default: inbox)", "default": "inbox"},
                "limit": {"type": "integer", "description": "Maximum number of messages", "default": 20},
                "start": {"type": "integer", "description": "Start index for pagination", "default": 0},
            },
            "required": ["user_id"],
        },
    },
    {
        "name": "get_message",
        "description": "Get a specific Zoho Mail message by ID",
        "inputSchema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                "message_id": {"type": "string", "description": "The message ID"},
                "folder_id": {"type": "string", "description": "Folder ID where the message is located"},
            },
            "required": ["user_id", "message_id", "folder_id"],
        },
    },
    {
        "name": "search_emails",
        "description": "Search emails in Zoho Mail",
        "inputSchema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                "search_key": {"type": "string", "description": "Search query string"},
                "limit": {"type": "integer", "default": 20},
            },
            "required": ["user_id", "search_key"],
        },
    },
    {
        "name": "send_email",
        "description": "Send an email via Zoho Mail",
        "inputSchema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                "to_address": {"type": "string", "description": "Recipient email address"},
                "subject": {"type": "string", "description": "Email subject"},
                "content": {"type": "string", "description": "Email body content"},
                "cc_address": {"type": "string", "description": "CC recipients"},
                "bcc_address": {"type": "string", "description": "BCC recipients"},
            },
            "required": ["user_id", "to_address", "subject", "content"],
        },
    },
    {
        "name": "get_folders",
        "description": "Get all Zoho Mail folders",
        "inputSchema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "The user ID for Nango connection"},
            },
            "required": ["user_id"],
        },
    },
    {
        "name": "get_account_info",
        "description": "Get Zoho Mail account information",
        "inputSchema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "The user ID for Nango connection"},
            },
            "required": ["user_id"],
        },
    },
]


async def get_zoho_client(user_id: str) -> Optional[httpx.AsyncClient]:
    """Get an authenticated httpx client for Zoho Mail API."""
    credentials = await get_connection_credentials("zoho-mail", user_id)
    if not credentials or not credentials.get("access_token"):
        return None

    return httpx.AsyncClient(
        base_url=ZOHO_MAIL_API_BASE,
        headers={"Authorization": f"Zoho-oauthtoken {credentials['access_token']}"},
        timeout=30.0,
    )


async def get_account_id(client: httpx.AsyncClient) -> Optional[str]:
    """Get the Zoho Mail account ID for the authenticated user."""
    try:
        response = await client.get("/accounts")
        response.raise_for_status()
        data = response.json()
        accounts = data.get("data", [])
        if accounts:
            return accounts[0].get("accountId")
        return None
    except Exception as e:
        logger.error(f"Error getting account ID: {e}")
        return None


async def list_messages(
    user_id: str,
    folder_id: str = "inbox",
    limit: int = 20,
    start: int = 0,
) -> Dict[str, Any]:
    """List Zoho Mail messages."""
    client = await get_zoho_client(user_id)
    if not client:
        return {"error": "Not authenticated with Zoho. Please connect your Zoho account."}

    try:
        async with client:
            account_id = await get_account_id(client)
            if not account_id:
                return {"error": "Could not get Zoho Mail account ID"}

            response = await client.get(
                f"/accounts/{account_id}/messages/view",
                params={
                    "folderId": folder_id,
                    "limit": limit,
                    "start": start,
                },
            )
            response.raise_for_status()
            data = response.json()

            messages = []
            for msg in data.get("data", []):
                messages.append({
                    "id": msg.get("messageId"),
                    "folderId": msg.get("folderId"),
                    "from": msg.get("fromAddress"),
                    "to": msg.get("toAddress"),
                    "subject": msg.get("subject", "(No Subject)"),
                    "receivedTime": msg.get("receivedTime"),
                    "hasAttachment": msg.get("hasAttachment", False),
                    "isRead": msg.get("isRead", False),
                    "summary": msg.get("summary", ""),
                })

            return {
                "messages": messages,
                "total": len(messages),
            }

    except httpx.HTTPStatusError as e:
        logger.error(f"Zoho Mail API error: {e.response.status_code}")
        return {"error": f"Zoho Mail API error: {e.response.status_code}"}
    except Exception as e:
        logger.exception("Error listing Zoho Mail messages")
        return {"error": str(e)}


async def get_message(
    user_id: str,
    message_id: str,
    folder_id: str,
) -> Dict[str, Any]:
    """Get a specific Zoho Mail message."""
    client = await get_zoho_client(user_id)
    if not client:
        return {"error": "Not authenticated with Zoho. Please connect your Zoho account."}

    try:
        async with client:
            account_id = await get_account_id(client)
            if not account_id:
                return {"error": "Could not get Zoho Mail account ID"}

            response = await client.get(
                f"/accounts/{account_id}/folders/{folder_id}/messages/{message_id}/content",
            )
            response.raise_for_status()
            data = response.json()

            msg_data = data.get("data", {})
            return {
                "id": msg_data.get("messageId"),
                "from": msg_data.get("fromAddress"),
                "to": msg_data.get("toAddress"),
                "cc": msg_data.get("ccAddress"),
                "subject": msg_data.get("subject", "(No Subject)"),
                "content": msg_data.get("content", ""),
                "receivedTime": msg_data.get("receivedTime"),
                "hasAttachment": msg_data.get("hasAttachment", False),
            }

    except httpx.HTTPStatusError as e:
        return {"error": f"Zoho Mail API error: {e.response.status_code}"}
    except Exception as e:
        logger.exception("Error getting Zoho Mail message")
        return {"error": str(e)}


async def search_emails(
    user_id: str,
    search_key: str,
    limit: int = 20,
) -> Dict[str, Any]:
    """Search emails in Zoho Mail."""
    client = await get_zoho_client(user_id)
    if not client:
        return {"error": "Not authenticated with Zoho. Please connect your Zoho account."}

    try:
        async with client:
            account_id = await get_account_id(client)
            if not account_id:
                return {"error": "Could not get Zoho Mail account ID"}

            response = await client.get(
                f"/accounts/{account_id}/messages/search",
                params={
                    "searchKey": search_key,
                    "limit": limit,
                },
            )
            response.raise_for_status()
            data = response.json()

            messages = []
            for msg in data.get("data", []):
                messages.append({
                    "id": msg.get("messageId"),
                    "folderId": msg.get("folderId"),
                    "from": msg.get("fromAddress"),
                    "subject": msg.get("subject", "(No Subject)"),
                    "receivedTime": msg.get("receivedTime"),
                    "summary": msg.get("summary", ""),
                })

            return {
                "messages": messages,
                "total": len(messages),
            }

    except httpx.HTTPStatusError as e:
        return {"error": f"Zoho Mail API error: {e.response.status_code}"}
    except Exception as e:
        logger.exception("Error searching Zoho Mail")
        return {"error": str(e)}


async def send_email(
    user_id: str,
    to_address: str,
    subject: str,
    content: str,
    cc_address: Optional[str] = None,
    bcc_address: Optional[str] = None,
) -> Dict[str, Any]:
    """Send an email via Zoho Mail."""
    client = await get_zoho_client(user_id)
    if not client:
        return {"error": "Not authenticated with Zoho. Please connect your Zoho account."}

    try:
        async with client:
            account_id = await get_account_id(client)
            if not account_id:
                return {"error": "Could not get Zoho Mail account ID"}

            payload = {
                "toAddress": to_address,
                "subject": subject,
                "content": content,
            }
            if cc_address:
                payload["ccAddress"] = cc_address
            if bcc_address:
                payload["bccAddress"] = bcc_address

            response = await client.post(
                f"/accounts/{account_id}/messages",
                json=payload,
            )
            response.raise_for_status()
            data = response.json()

            return {
                "success": True,
                "messageId": data.get("data", {}).get("messageId"),
            }

    except httpx.HTTPStatusError as e:
        return {"error": f"Zoho Mail API error: {e.response.status_code}"}
    except Exception as e:
        logger.exception("Error sending Zoho Mail")
        return {"error": str(e)}


async def get_folders(user_id: str) -> Dict[str, Any]:
    """Get all Zoho Mail folders."""
    client = await get_zoho_client(user_id)
    if not client:
        return {"error": "Not authenticated with Zoho. Please connect your Zoho account."}

    try:
        async with client:
            account_id = await get_account_id(client)
            if not account_id:
                return {"error": "Could not get Zoho Mail account ID"}

            response = await client.get(f"/accounts/{account_id}/folders")
            response.raise_for_status()
            data = response.json()

            return {
                "folders": [
                    {
                        "id": folder.get("folderId"),
                        "name": folder.get("folderName"),
                        "path": folder.get("folderPath"),
                        "unreadCount": folder.get("unreadCount", 0),
                    }
                    for folder in data.get("data", [])
                ]
            }

    except httpx.HTTPStatusError as e:
        return {"error": f"Zoho Mail API error: {e.response.status_code}"}
    except Exception as e:
        logger.exception("Error getting Zoho Mail folders")
        return {"error": str(e)}


async def get_account_info(user_id: str) -> Dict[str, Any]:
    """Get Zoho Mail account information."""
    client = await get_zoho_client(user_id)
    if not client:
        return {"error": "Not authenticated with Zoho. Please connect your Zoho account."}

    try:
        async with client:
            response = await client.get("/accounts")
            response.raise_for_status()
            data = response.json()

            accounts = data.get("data", [])
            if not accounts:
                return {"error": "No Zoho Mail account found"}

            account = accounts[0]
            return {
                "accountId": account.get("accountId"),
                "emailAddress": account.get("primaryEmailAddress"),
                "displayName": account.get("displayName"),
                "accountType": account.get("accountType"),
            }

    except httpx.HTTPStatusError as e:
        return {"error": f"Zoho Mail API error: {e.response.status_code}"}
    except Exception as e:
        logger.exception("Error getting Zoho Mail account info")
        return {"error": str(e)}


# Tool handler mapping
TOOL_HANDLERS = {
    "list_messages": list_messages,
    "get_message": get_message,
    "search_emails": search_emails,
    "send_email": send_email,
    "get_folders": get_folders,
    "get_account_info": get_account_info,
}


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "zoho-mail-mcp",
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

            if tool_name not in TOOL_HANDLERS:
                return MCPResponse(
                    id=request.id,
                    error={"code": -32601, "message": f"Tool not found: {tool_name}"},
                )

            handler = TOOL_HANDLERS[tool_name]
            result = await handler(**arguments)

            return MCPResponse(
                id=request.id,
                result={"content": [{"type": "text", "text": json.dumps(result, indent=2)}]},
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
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 8021)))
