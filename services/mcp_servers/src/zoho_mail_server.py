"""Zoho Mail MCP Server - Access Zoho Mail via Nango OAuth."""

import json
import logging
import os
import re
from datetime import datetime
from typing import Any

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .nango_client import get_connection_credentials, proxy_request

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def extract_zoho_message_id(message_input: str) -> str:
    """
    Extract Zoho Mail message ID from input string.
    Handles cases where agent passes full description like "Message ID: abc123xyz"
    or just the ID "abc123xyz".
    
    Zoho Mail message IDs are typically alphanumeric strings.
    """
    if not message_input:
        return message_input
    
    # Pattern: Match alphanumeric strings (Zoho Mail message ID format)
    # Also handles patterns like "ID: abc123xyz" or "message_id: abc123xyz"
    pattern = r'[a-zA-Z0-9_-]{10,}'
    match = re.search(pattern, message_input)
    
    if match:
        extracted_id = match.group(0)
        if extracted_id != message_input:
            logger.info(f"   🔍 Extracted message ID '{extracted_id}' from input: '{message_input}'")
        return extracted_id
    
    # If no pattern match, return as-is
    return message_input


def extract_zoho_folder_id(folder_input: str) -> str:
    """
    Extract Zoho Mail folder ID from input string.
    Handles cases where agent passes full description like "Inbox (ID: inbox123)"
    or just the ID "inbox123" or folder name "inbox".
    
    Zoho Mail folder IDs can be strings like "inbox", "sent", or alphanumeric IDs.
    """
    if not folder_input:
        return folder_input
    
    # Common folder names (case-insensitive)
    common_folders = ["inbox", "sent", "drafts", "trash", "spam"]
    folder_lower = folder_input.lower().strip()
    
    # Check if it's a common folder name
    for folder in common_folders:
        if folder in folder_lower:
            if folder != folder_input:
                logger.info(f"   🔍 Extracted folder ID '{folder}' from input: '{folder_input}'")
            return folder
    
    # Pattern: Match alphanumeric strings (Zoho Mail folder ID format)
    # Also handles patterns like "ID: inbox123" or "(ID: inbox123)"
    pattern = r'[a-zA-Z0-9_-]+'
    match = re.search(pattern, folder_input)
    
    if match:
        extracted_id = match.group(0)
        if extracted_id != folder_input:
            logger.info(f"   🔍 Extracted folder ID '{extracted_id}' from input: '{folder_input}'")
        return extracted_id
    
    # If no pattern match, return as-is
    return folder_input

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
NANGO_API_URL = "https://api.nango.dev"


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
        "description": "List Zoho Mail messages from inbox or specified folder. Returns message metadata (id, subject, from, receivedTime) and summary for each message. The summaries contain enough information for most tasks - you typically don't need to call get_message for each message unless the user specifically requests full email body content. Use 'limit' and 'start' parameters for pagination. For 'all emails' or large result sets, use a high limit value (e.g., 100-500) and increment 'start' to fetch more pages. REQUIRED: 'user_id'. OPTIONAL: 'folder_id' (default: 'inbox' - will be automatically resolved to numeric folder ID), 'limit' (default: 20), 'start' (default: 0 for pagination offset). Note: If you need to specify a folder other than inbox, use get_folders first to get the numeric folder ID, or pass the folder name (e.g., 'inbox', 'sent') and it will be automatically resolved.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                "folder_id": {"type": "string", "description": "Folder ID (default: 'inbox'). To find folder IDs, use the 'get_folders' tool first. If you pass a description like 'Inbox (ID: inbox123)', the ID will be automatically extracted.", "default": "inbox"},
                "limit": {"type": "integer", "description": "Maximum number of messages to return (default: 20). For 'all emails' or large result sets, use a high value like 100-500 to fetch more messages at once.", "default": 20},
                "start": {"type": "integer", "description": "Start index for pagination (default: 0). Use this to fetch the next page of results (e.g., start=0 for first page, start=50 for second page if limit=50).", "default": 0},
            },
            "required": ["user_id"],
        },
    },
    {
        "name": "get_message",
        "description": "Get full email body content for a specific Zoho Mail message by ID. Use this ONLY when you need the complete email body text - it's slower and should be avoided if summaries from list_messages are sufficient. For summarization tasks, the summaries from list_messages usually contain enough information. REQUIRED: 'message_id' (the Zoho Mail message ID), 'folder_id' (the folder ID where the message is located). To find folder IDs, use the 'get_folders' tool first. Note: 'user_id' is automatically provided by the system.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "[AUTO-PROVIDED] User ID - automatically handled by the system, do not specify"},
                "message_id": {"type": "string", "description": "REQUIRED: The Zoho Mail message ID (obtain from list_messages or search_emails). If you pass a description like 'Message ID: abc123xyz', the ID will be automatically extracted."},
                "folder_id": {"type": "string", "description": "REQUIRED: Folder ID where the message is located (obtain from get_folders tool or from the message's folderId field in list_messages/search_emails results). If you pass a description like 'Inbox (ID: inbox123)', the ID will be automatically extracted."},
            },
            "required": ["user_id", "message_id", "folder_id"],
        },
    },
    {
        "name": "search_emails",
        "description": "Search emails in Zoho Mail using a search query. Returns message metadata (id, subject, from, receivedTime) and summaries for each matching message. The summaries contain enough information for summarization tasks - you typically don't need to call get_message for each message unless the user specifically requests full email body content. REQUIRED: 'search_key' parameter with search text. OPTIONAL: 'limit' (default: 20, use higher values like 100-500 for comprehensive searches). Note: 'user_id' is automatically provided by the system. Search syntax: Plain text (e.g., 'test') will automatically search in email content. For advanced searches, use 'subject:keyword', 'sender:email@example.com', or 'content:keyword'. The tool automatically formats plain text searches to use 'content:' prefix.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "[AUTO-PROVIDED] User ID - automatically handled by the system, do not specify"},
                "search_key": {"type": "string", "description": "REQUIRED: Search query string. Plain text (e.g., 'test') will automatically search in email content. For advanced searches, use 'subject:keyword' to search subject, 'sender:email@example.com' to search by sender, or 'content:keyword' to search content. The tool automatically formats plain text to use 'content:' prefix."},
                "limit": {"type": "integer", "description": "OPTIONAL: Maximum results to return (default: 20). For comprehensive searches, use a high value like 100-500 to ensure all matching emails are returned.", "default": 20},
            },
            "required": ["user_id", "search_key"],
        },
    },
    {
        "name": "send_email",
        "description": "Send an email via Zoho Mail. REQUIRED: 'to_address' (recipient email address), 'subject' (email subject line), 'content' (email body in plain text or HTML). OPTIONAL: 'cc_address', 'bcc_address' (comma-separated email addresses). Note: 'user_id' is automatically provided by the system.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "[AUTO-PROVIDED] User ID - automatically handled by the system, do not specify"},
                "to_address": {"type": "string", "description": "REQUIRED: Recipient email address"},
                "subject": {"type": "string", "description": "REQUIRED: Email subject line"},
                "content": {"type": "string", "description": "REQUIRED: Email body content (plain text or HTML)"},
                "cc_address": {"type": "string", "description": "OPTIONAL: CC recipients (comma-separated email addresses)"},
                "bcc_address": {"type": "string", "description": "OPTIONAL: BCC recipients (comma-separated email addresses)"},
            },
            "required": ["user_id", "to_address", "subject", "content"],
        },
    },
    {
        "name": "get_folders",
        "description": "Get all Zoho Mail folders. Use this tool to discover folder IDs needed for operations like list_messages (to specify a folder other than inbox) or get_message (which requires a folder_id). Returns folder 'id' field which is required for folder-specific operations. Note: 'user_id' is automatically provided by the system.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "[AUTO-PROVIDED] User ID - automatically handled by the system, do not specify"},
            },
            "required": ["user_id"],
        },
    },
    {
        "name": "get_account_info",
        "description": "Get Zoho Mail account information including account ID, email address, display name, and account type. Note: 'user_id' is automatically provided by the system.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "[AUTO-PROVIDED] User ID - automatically handled by the system, do not specify"},
            },
            "required": ["user_id"],
        },
    },
]


async def get_connection_id(
    user_id: str, 
    expected_connection_id: str | None = None
) -> tuple[str | None, str | None]:
    """
    Get connection ID for Zoho Mail.
    Returns (connection_id, None) if found, (None, error_message) if not.
    
    SECURITY: When expected_connection_id is provided, validates that the connection
    belongs to the user (user isolation enforcement).
    """
    import httpx
    import os
    nango_secret = os.getenv("NANGO_SECRET_KEY")
    if not nango_secret:
        return None, "NANGO_SECRET_KEY not configured"
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{NANGO_API_URL}/connections",
                headers={"Authorization": f"Bearer {nango_secret}"},
            )
            response.raise_for_status()
            connections = response.json().get("connections", [])
            
            for conn in connections:
                conn_user_id = conn.get("end_user", {}).get("id")
                conn_provider = conn.get("provider_config_key")
                connection_id = conn.get("connection_id")
                
                # If expected_connection_id is provided, validate ownership
                if expected_connection_id:
                    if (connection_id == expected_connection_id and 
                        conn_provider == "zoho-mail"):
                        # Verify the user owns this connection
                        if conn_user_id != user_id:
                            logger.warning(
                                f"🔒 [Security] User {user_id} attempted to access "
                                f"connection {expected_connection_id} owned by {conn_user_id}"
                            )
                            return None, "Access denied: Connection does not belong to this user."
                        return connection_id, None
                else:
                    # Default behavior: find connection by user_id
                    if conn_user_id == user_id and conn_provider == "zoho-mail":
                        if connection_id:
                            return connection_id, None
                            
    except Exception as e:
        logger.error(f"Error getting connection ID: {e}")
        return None, f"Failed to get Zoho Mail connection: {str(e)}"
    
    return None, "Not authenticated with Zoho. Please connect your Zoho account."


async def get_account_id(user_id: str, connection_id: str) -> str | None:
    """Get the Zoho Mail account ID for the authenticated user using Nango proxy."""
    try:
        data = await proxy_request(
            provider="zoho-mail",
            connection_id=connection_id,
            method="GET",
            endpoint="api/accounts",
        )
        if not data:
            return None
        
        accounts = data.get("data", [])
        if accounts:
            return accounts[0].get("accountId")
        return None
    except Exception as e:
        logger.error(f"Error getting account ID: {e}")
        return None


async def discover_folder_id(
    user_id: str, 
    connection_id: str, 
    account_id: str, 
    folder_name_or_id: str
) -> str | None:
    """
    Discover numeric folder ID from folder name or return ID if already numeric.
    
    Zoho Mail API requires numeric folder IDs (e.g., "8451690000000002014"), not string names.
    This function resolves folder names like "inbox" to their numeric IDs.
    """
    if not folder_name_or_id:
        return None
    
    # Check if it's already a numeric ID (Zoho folder IDs are long numbers, typically 19+ digits)
    # Also check if it's a numeric string that could be a folder ID
    if folder_name_or_id.isdigit():
        # If it's a long number (likely a folder ID), return as-is
        if len(folder_name_or_id) >= 10:
            return folder_name_or_id
        # If it's a short number, might still be an ID, but less likely
        # We'll still try to discover to be safe
    
    # It's a folder name, need to discover the ID
    try:
        data = await proxy_request(
            provider="zoho-mail",
            connection_id=connection_id,
            method="GET",
            endpoint=f"api/accounts/{account_id}/folders",
        )
        
        if not data:
            return None
        
        folders = data.get("data", [])
        folder_name_lower = folder_name_or_id.lower().strip()
        
        logger.debug(f"   🔍 Searching {len(folders)} folders for '{folder_name_or_id}'")
        
        # Try to find folder by name (case-insensitive)
        for folder in folders:
            folder_name = folder.get("folderName", "").lower()
            folder_type = folder.get("folderType", "").lower()
            folder_id = folder.get("folderId")
            folder_mode = str(folder.get("mode", ""))  # Convert to string for comparison
            
            # Match by folderName or folderType
            # Also check if folderName contains the search term (for partial matches)
            # Special case: inbox has mode="1" in Zoho Mail
            matches = (
                folder_name == folder_name_lower or 
                folder_type == folder_name_lower or
                folder_name.startswith(folder_name_lower) or
                (folder_name_lower == "inbox" and folder_mode == "1") or
                (folder_name_lower == "inbox" and folder_name == "inbox")
            )
            
            if matches:
                resolved_id = str(folder_id) if folder_id else None
                if resolved_id:
                    logger.info(f"   🔍 Discovered folder ID '{resolved_id}' for folder name '{folder_name_or_id}' (matched: folderName='{folder.get('folderName')}', mode={folder_mode})")
                    return resolved_id
        
        # Log available folders for debugging if not found
        logger.warning(f"   ⚠️ Folder '{folder_name_or_id}' not found. Available folders: {[f.get('folderName') for f in folders[:5]]}")
        
        # If not found, return None (will cause error with helpful message)
        return None
        
    except Exception as e:
        logger.error(f"Error discovering folder ID: {e}")
        return None


async def list_messages(
    user_id: str,
    folder_id: str = "inbox",
    limit: int = 20,
    start: int = 0,
    _connection_id: str | None = None,
) -> dict[str, Any]:
    """List Zoho Mail messages with user isolation."""
    connection_id, error = await get_connection_id(user_id, expected_connection_id=_connection_id)
    if error:
        return {"error": error}

    # Extract folder ID in case agent passed full description
    extracted_folder_id = extract_zoho_folder_id(folder_id)

    try:
        account_id = await get_account_id(user_id, connection_id)
        if not account_id:
            return {"error": "Could not get Zoho Mail account ID"}

        # Discover numeric folder ID if a folder name was provided
        # Zoho Mail API requires numeric folder IDs, not string names
        logger.info(f"   🔍 Resolving folder ID for '{extracted_folder_id}'...")
        resolved_folder_id = await discover_folder_id(
            user_id, connection_id, account_id, extracted_folder_id
        )
        
        if not resolved_folder_id:
            logger.error(f"   ❌ Could not resolve folder ID for '{extracted_folder_id}'")
            return {
                "error": f"Could not find folder ID for '{extracted_folder_id}'. Use get_folders tool to discover available folder IDs.",
                "suggestion": "Call get_folders first to get the numeric folder ID, then use that ID in list_messages"
            }

        logger.info(f"   ✅ Using folder ID: {resolved_folder_id}")
        params = {
            "folderId": resolved_folder_id,
            "limit": limit,
            "start": start,
        }
        
        data = await proxy_request(
            provider="zoho-mail",
            connection_id=connection_id,
            method="GET",
            endpoint=f"api/accounts/{account_id}/messages/view",
            params=params,
        )
        
        if not data:
            return {"error": "Failed to fetch messages from Zoho Mail API"}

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

    except Exception as e:
        logger.exception("Error listing Zoho Mail messages")
        return {"error": str(e)}


async def get_message(
    user_id: str,
    message_id: str,
    folder_id: str,
    _connection_id: str | None = None,
) -> dict[str, Any]:
    """Get a specific Zoho Mail message with user isolation."""
    connection_id, error = await get_connection_id(user_id, expected_connection_id=_connection_id)
    if error:
        return {"error": error}

    # Extract IDs in case agent passed full descriptions
    extracted_message_id = extract_zoho_message_id(message_id)
    extracted_folder_id = extract_zoho_folder_id(folder_id)

    try:
        account_id = await get_account_id(user_id, connection_id)
        if not account_id:
            return {"error": "Could not get Zoho Mail account ID"}

        # Discover numeric folder ID if a folder name was provided
        logger.info(f"   🔍 Resolving folder ID for '{extracted_folder_id}'...")
        resolved_folder_id = await discover_folder_id(
            user_id, connection_id, account_id, extracted_folder_id
        )
        
        if not resolved_folder_id:
            logger.error(f"   ❌ Could not resolve folder ID for '{extracted_folder_id}'")
            return {
                "error": f"Could not find folder ID for '{extracted_folder_id}'. Use get_folders tool to discover available folder IDs.",
                "suggestion": "Call get_folders first to get the numeric folder ID, then use that ID in get_message"
            }

        logger.info(f"   ✅ Using folder ID: {resolved_folder_id}")
        
        # Zoho Mail API has separate endpoints for metadata and content
        # We need to call both to get complete message information
        # 1. Get message metadata (subject, from, to, etc.)
        details_data = await proxy_request(
            provider="zoho-mail",
            connection_id=connection_id,
            method="GET",
            endpoint=f"api/accounts/{account_id}/folders/{resolved_folder_id}/messages/{extracted_message_id}/details",
        )
        
        # 2. Get message content (email body)
        content_data = await proxy_request(
            provider="zoho-mail",
            connection_id=connection_id,
            method="GET",
            endpoint=f"api/accounts/{account_id}/folders/{resolved_folder_id}/messages/{extracted_message_id}/content",
        )
        
        if not details_data:
            return {"error": "Failed to fetch message metadata from Zoho Mail API"}
        
        if not content_data:
            return {"error": "Failed to fetch message content from Zoho Mail API"}

        # Combine metadata and content
        msg_metadata = details_data.get("data", {})
        msg_content = content_data.get("data", {})
        
        return {
            "id": msg_metadata.get("messageId") or msg_content.get("messageId"),
            "from": msg_metadata.get("fromAddress"),
            "to": msg_metadata.get("toAddress"),
            "cc": msg_metadata.get("ccAddress"),
            "subject": msg_metadata.get("subject", "(No Subject)"),
            "content": msg_content.get("content", ""),
            "receivedTime": msg_metadata.get("receivedTime"),
            "sentDateInGMT": msg_metadata.get("sentDateInGMT"),
            "hasAttachment": msg_metadata.get("hasAttachment", False),
            "summary": msg_metadata.get("summary", ""),
            "size": msg_metadata.get("size"),
        }

    except Exception as e:
        logger.exception("Error getting Zoho Mail message")
        return {"error": str(e)}


def format_zoho_search_key(search_key: str) -> str:
    """
    Format search key for Zoho Mail API.
    
    Zoho Mail requires specific search syntax:
    - Plain text searches should use 'content:' or 'entire:' prefix
    - Already formatted searches (with colons) are passed as-is
    - Examples: 'test' -> 'content:test', 'subject:meeting' -> 'subject:meeting'
    """
    search_key = search_key.strip()
    
    # If it already contains a colon, assume it's already formatted
    # (e.g., "subject:test", "sender:email@example.com", "content:keyword")
    if ":" in search_key:
        return search_key
    
    # For plain text, use 'content:' prefix to search in email content
    # This searches in subject, body, and other content fields
    return f"content:{search_key}"


async def search_emails(
    user_id: str,
    search_key: str,
    limit: int = 20,
    _connection_id: str | None = None,
) -> dict[str, Any]:
    """Search emails in Zoho Mail with user isolation."""
    connection_id, error = await get_connection_id(user_id, expected_connection_id=_connection_id)
    if error:
        return {"error": error}

    try:
        account_id = await get_account_id(user_id, connection_id)
        if not account_id:
            return {"error": "Could not get Zoho Mail account ID"}

        # Validate limit parameter (Zoho Mail API requires 1-200)
        if limit < 1 or limit > 200:
            return {"error": f"Limit must be between 1 and 200, got {limit}"}
        
        # Format search key according to Zoho Mail API requirements
        formatted_search_key = format_zoho_search_key(search_key)
        logger.info(f"   🔍 Formatted search key: '{search_key}' -> '{formatted_search_key}'")
        
        params = {
            "searchKey": formatted_search_key,
            "limit": limit,
        }
        
        data = await proxy_request(
            provider="zoho-mail",
            connection_id=connection_id,
            method="GET",
            endpoint=f"api/accounts/{account_id}/messages/search",
            params=params,
        )
        
        if not data:
            return {
                "error": "Failed to search emails from Zoho Mail API",
                "suggestion": "Zoho Mail search requires specific syntax. Use 'content:keyword' for content search, 'subject:keyword' for subject search, 'sender:email@example.com' for sender search, etc."
            }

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

    except Exception as e:
        logger.exception("Error searching Zoho Mail")
        return {"error": str(e)}


async def send_email(
    user_id: str,
    to_address: str,
    subject: str,
    content: str,
    cc_address: str | None = None,
    bcc_address: str | None = None,
    _connection_id: str | None = None,
) -> dict[str, Any]:
    """Send an email via Zoho Mail with user isolation."""
    connection_id, error = await get_connection_id(user_id, expected_connection_id=_connection_id)
    if error:
        return {"error": error}

    try:
        account_id = await get_account_id(user_id, connection_id)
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

        data = await proxy_request(
            provider="zoho-mail",
            connection_id=connection_id,
            method="POST",
            endpoint=f"api/accounts/{account_id}/messages",
            json_data=payload,
        )
        
        if not data:
            return {"error": "Failed to send email via Zoho Mail API"}

        return {
            "success": True,
            "messageId": data.get("data", {}).get("messageId"),
        }

    except Exception as e:
        logger.exception("Error sending Zoho Mail")
        return {"error": str(e)}


async def get_folders(user_id: str, _connection_id: str | None = None) -> dict[str, Any]:
    """Get all Zoho Mail folders with user isolation."""
    connection_id, error = await get_connection_id(user_id, expected_connection_id=_connection_id)
    if error:
        return {"error": error}

    try:
        account_id = await get_account_id(user_id, connection_id)
        if not account_id:
            return {"error": "Could not get Zoho Mail account ID"}

        data = await proxy_request(
            provider="zoho-mail",
            connection_id=connection_id,
            method="GET",
            endpoint=f"api/accounts/{account_id}/folders",
        )
        
        if not data:
            return {"error": "Failed to fetch folders from Zoho Mail API"}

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

    except Exception as e:
        logger.exception("Error getting Zoho Mail folders")
        return {"error": str(e)}


async def get_account_info(user_id: str, _connection_id: str | None = None) -> dict[str, Any]:
    """Get Zoho Mail account information with user isolation."""
    connection_id, error = await get_connection_id(user_id, expected_connection_id=_connection_id)
    if error:
        return {"error": error}

    try:
        data = await proxy_request(
            provider="zoho-mail",
            connection_id=connection_id,
            method="GET",
            endpoint="api/accounts",
        )
        
        if not data:
            return {"error": "Failed to fetch account info from Zoho Mail API"}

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
            
            # Extract _connection_id from _meta for user isolation
            _connection_id = None
            if "_meta" in arguments:
                _connection_id = arguments.pop("_meta", {}).get("connection_id")
            
            # Inject _connection_id for user isolation
            if _connection_id:
                arguments["_connection_id"] = _connection_id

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
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 8781)))
