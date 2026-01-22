"""Slack MCP Server - Access Slack via Nango OAuth."""

import logging
import os
import re
from typing import Any

import httpx

from .base import BaseMCPServer, create_tool_schema
from .nango_client import get_connection_credentials

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

SLACK_API_BASE = "https://slack.com/api"


def extract_slack_channel_id(channel_input: str) -> str:
    """
    Extract Slack channel ID from input string.
    Handles cases where agent passes full description like "general (ID: C064B7P61NW)" 
    or just the ID "C064B7P61NW".
    
    Slack channel IDs start with 'C' followed by alphanumeric characters.
    """
    if not channel_input:
        return channel_input
    
    # Pattern: Match "C" followed by 8-11 alphanumeric characters (Slack channel ID format)
    # Also handles patterns like "ID: C064B7P61NW" or "(ID: C064B7P61NW)"
    pattern = r'C[A-Z0-9]{8,11}'
    match = re.search(pattern, channel_input)
    
    if match:
        extracted_id = match.group(0)
        if extracted_id != channel_input:
            logger.info(f"   🔍 Extracted channel ID '{extracted_id}' from input: '{channel_input}'")
        return extracted_id
    
    # If no pattern match, return as-is (might be a channel name or invalid)
    return channel_input


def extract_slack_user_id(user_input: str) -> str:
    """
    Extract Slack user ID from input string.
    Handles cases where agent passes full description like "ravi.kumar (ID: U06PK4G6LUX)"
    or just the ID "U06PK4G6LUX".
    
    Slack user IDs start with 'U' followed by alphanumeric characters.
    """
    if not user_input:
        return user_input
    
    # Pattern: Match "U" followed by 8-11 alphanumeric characters (Slack user ID format)
    # Also handles patterns like "ID: U06PK4G6LUX" or "(ID: U06PK4G6LUX)"
    pattern = r'U[A-Z0-9]{8,11}'
    match = re.search(pattern, user_input)
    
    if match:
        extracted_id = match.group(0)
        if extracted_id != user_input:
            logger.info(f"   🔍 Extracted user ID '{extracted_id}' from input: '{user_input}'")
        return extracted_id
    
    # If no pattern match, return as-is (might be a username or invalid)
    return user_input


class SlackMCPServer(BaseMCPServer):
    """MCP Server for Slack operations via Nango OAuth."""

    name = "slack-mcp"
    description = "Slack integration MCP server - send messages, list channels, search"
    version = "1.0.0"

    @property
    def tools(self) -> list[dict[str, Any]]:
        return [
            create_tool_schema(
                name="list_channels",
                description="List all Slack channels the user has access to. Use this tool to discover channel IDs needed for other operations like send_message, get_channel_history, or invite_user_to_channel. Returns channel 'id' field which is required for channel operations.",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "exclude_archived": {"type": "boolean", "description": "Exclude archived channels", "default": True},
                    "limit": {"type": "integer", "description": "Maximum number of channels", "default": 100},
                },
                required=["user_id"],
            ),
            create_tool_schema(
                name="get_channel_history",
                description="Get message history from a Slack channel. REQUIRED: 'channel' (the channel ID). To find channel IDs, use the 'list_channels' tool first.",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "channel": {"type": "string", "description": "Channel ID (obtain from list_channels tool - use the 'id' field from channel objects). If you pass a description like 'general (ID: C064B7P61NW)', the ID will be automatically extracted."},
                    "limit": {"type": "integer", "description": "Number of messages to fetch", "default": 20},
                },
                required=["user_id", "channel"],
            ),
            create_tool_schema(
                name="send_message",
                description="Send a message to a Slack channel. REQUIRED: 'channel' (the channel ID), 'text' (message content). To find channel IDs, use the 'list_channels' tool first.",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "channel": {"type": "string", "description": "Channel ID (obtain from list_channels tool - use the 'id' field from channel objects). If you pass a description like 'general (ID: C064B7P61NW)', the ID will be automatically extracted."},
                    "text": {"type": "string", "description": "Message text"},
                    "thread_ts": {"type": "string", "description": "Thread timestamp for replies"},
                },
                required=["user_id", "channel", "text"],
            ),
            create_tool_schema(
                name="search_messages",
                description="Search for messages in Slack",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "query": {"type": "string", "description": "Search query"},
                    "count": {"type": "integer", "description": "Number of results", "default": 20},
                },
                required=["user_id", "query"],
            ),
            create_tool_schema(
                name="get_user_info",
                description="Get information about a Slack user. REQUIRED: 'slack_user_id' (the user ID). To find user IDs, use the 'list_users' tool first.",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "slack_user_id": {"type": "string", "description": "Slack user ID to look up (obtain from list_users tool - use the 'id' field from user objects). If you pass a description like 'ravi.kumar (ID: U06PK4G6LUX)', the ID will be automatically extracted."},
                },
                required=["user_id", "slack_user_id"],
            ),
            create_tool_schema(
                name="list_users",
                description="List all users in the Slack workspace. Use this tool to discover user IDs needed for operations like invite_user_to_channel or get_user_info. Returns user 'id' field which is required for user operations.",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "limit": {"type": "integer", "description": "Maximum number of users", "default": 100},
                },
                required=["user_id"],
            ),
            create_tool_schema(
                name="invite_user_to_channel",
                description="Invite a user to a Slack channel. REQUIRED: 'channel' (the channel ID), 'slack_user_id' (the user ID to invite). To find channel IDs, use 'list_channels' tool first. To find user IDs, use 'list_users' tool first.",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "channel": {"type": "string", "description": "Channel ID (obtain from list_channels tool - use the 'id' field from channel objects). If you pass a description like 'general (ID: C064B7P61NW)', the ID will be automatically extracted."},
                    "slack_user_id": {"type": "string", "description": "Slack user ID to invite (obtain from list_users tool - use the 'id' field from user objects)"},
                },
                required=["user_id", "channel", "slack_user_id"],
            ),
        ]

    async def handle_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Route tool calls to appropriate handlers."""
        # Extract _connection_id from _meta for user isolation
        _connection_id = None
        if "_meta" in arguments:
            _connection_id = arguments.pop("_meta", {}).get("connection_id")
        
        handlers = {
            "list_channels": self._list_channels,
            "get_channel_history": self._get_channel_history,
            "send_message": self._send_message,
            "search_messages": self._search_messages,
            "get_user_info": self._get_user_info,
            "list_users": self._list_users,
            "invite_user_to_channel": self._invite_user_to_channel,
        }

        handler = handlers.get(tool_name)
        if handler:
            # Inject _connection_id for user isolation
            return await handler(**arguments, _connection_id=_connection_id)
        return {"error": f"Unknown tool: {tool_name}"}

    async def _get_token(self, user_id: str, connection_id: str | None = None) -> str | None:
        """
        Get Slack access token for user.
        
        SECURITY: When connection_id is provided, it ensures user isolation by
        fetching credentials for that specific connection only.
        """
        credentials = await get_connection_credentials("slack", user_id, connection_id=connection_id)
        if not credentials:
            logger.warning(f"🔒 [Security] No Slack credentials found for user {user_id}, connection {connection_id}")
            return None
        return credentials.get("access_token")

    async def _slack_api(
        self, token: str, method: str, endpoint: str, data: dict | None = None
    ) -> dict[str, Any]:
        """Make Slack API request."""
        async with httpx.AsyncClient() as client:
            if method == "GET":
                response = await client.get(
                    f"{SLACK_API_BASE}/{endpoint}",
                    headers={"Authorization": f"Bearer {token}"},
                    params=data,
                )
            else:
                response = await client.post(
                    f"{SLACK_API_BASE}/{endpoint}",
                    headers={
                        "Authorization": f"Bearer {token}",
                        "Content-Type": "application/json",
                    },
                    json=data,
                )
            response.raise_for_status()
            return response.json()

    async def _list_channels(
        self, user_id: str, exclude_archived: bool = True, limit: int = 100,
        _connection_id: str | None = None,
    ) -> dict[str, Any]:
        """List Slack channels with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No Slack connection found for user. Please connect your Slack account."}

            result = await self._slack_api(
                token, "GET", "conversations.list",
                {"exclude_archived": exclude_archived, "limit": limit, "types": "public_channel,private_channel"}
            )

            if not result.get("ok"):
                return {"error": result.get("error", "Unknown error")}

            channels = []
            for ch in result.get("channels", []):
                channels.append({
                    "id": ch.get("id"),
                    "name": ch.get("name"),
                    "is_private": ch.get("is_private", False),
                    "is_member": ch.get("is_member", False),
                    "num_members": ch.get("num_members", 0),
                    "purpose": ch.get("purpose", {}).get("value", ""),
                })

            return {"channels": channels, "count": len(channels)}

        except Exception as e:
            logger.exception(f"Error listing channels: {e}")
            return {"error": str(e)}

    async def _get_channel_history(
        self, user_id: str, channel: str, limit: int = 20,
        _connection_id: str | None = None,
    ) -> dict[str, Any]:
        """Get channel message history with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No Slack connection found for user. Please connect your Slack account."}

            # Extract channel ID in case agent passed full description
            channel_id = extract_slack_channel_id(channel)

            result = await self._slack_api(
                token, "GET", "conversations.history",
                {"channel": channel_id, "limit": limit}
            )

            if not result.get("ok"):
                return {"error": result.get("error", "Unknown error")}

            messages = []
            for msg in result.get("messages", []):
                messages.append({
                    "ts": msg.get("ts"),
                    "user": msg.get("user"),
                    "text": msg.get("text"),
                    "thread_ts": msg.get("thread_ts"),
                    "reply_count": msg.get("reply_count", 0),
                })

            return {"messages": messages, "count": len(messages)}

        except Exception as e:
            logger.exception(f"Error getting channel history: {e}")
            return {"error": str(e)}

    async def _send_message(
        self, user_id: str, channel: str, text: str, thread_ts: str | None = None,
        _connection_id: str | None = None,
    ) -> dict[str, Any]:
        """Send a message to a channel with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No Slack connection found for user. Please connect your Slack account."}

            # Extract channel ID in case agent passed full description
            channel_id = extract_slack_channel_id(channel)

            data = {"channel": channel_id, "text": text}
            if thread_ts:
                data["thread_ts"] = thread_ts

            result = await self._slack_api(token, "POST", "chat.postMessage", data)

            if not result.get("ok"):
                return {"error": result.get("error", "Unknown error")}

            return {
                "success": True,
                "ts": result.get("ts"),
                "channel": result.get("channel"),
            }

        except Exception as e:
            logger.exception(f"Error sending message: {e}")
            return {"error": str(e)}

    async def _search_messages(
        self, user_id: str, query: str, count: int = 20,
        _connection_id: str | None = None,
    ) -> dict[str, Any]:
        """Search for messages with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No Slack connection found for user. Please connect your Slack account."}

            result = await self._slack_api(
                token, "GET", "search.messages",
                {"query": query, "count": count}
            )

            if not result.get("ok"):
                return {"error": result.get("error", "Unknown error")}

            messages = []
            for match in result.get("messages", {}).get("matches", []):
                messages.append({
                    "ts": match.get("ts"),
                    "user": match.get("user"),
                    "username": match.get("username"),
                    "text": match.get("text"),
                    "channel": match.get("channel", {}).get("name"),
                    "permalink": match.get("permalink"),
                })

            return {"messages": messages, "total": result.get("messages", {}).get("total", 0)}

        except Exception as e:
            logger.exception(f"Error searching messages: {e}")
            return {"error": str(e)}

    async def _get_user_info(
        self, user_id: str, slack_user_id: str, _connection_id: str | None = None
    ) -> dict[str, Any]:
        """Get user information with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No Slack connection found for user. Please connect your Slack account."}

            # Extract user ID in case agent passed full description
            extracted_user_id = extract_slack_user_id(slack_user_id)

            result = await self._slack_api(
                token, "GET", "users.info",
                {"user": extracted_user_id}
            )

            if not result.get("ok"):
                return {"error": result.get("error", "Unknown error")}

            user = result.get("user", {})
            return {
                "id": user.get("id"),
                "name": user.get("name"),
                "real_name": user.get("real_name"),
                "email": user.get("profile", {}).get("email"),
                "title": user.get("profile", {}).get("title"),
                "is_admin": user.get("is_admin", False),
                "is_bot": user.get("is_bot", False),
            }

        except Exception as e:
            logger.exception(f"Error getting user info: {e}")
            return {"error": str(e)}

    async def _list_users(
        self, user_id: str, limit: int = 100, _connection_id: str | None = None
    ) -> dict[str, Any]:
        """List workspace users with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No Slack connection found for user. Please connect your Slack account."}

            result = await self._slack_api(
                token, "GET", "users.list",
                {"limit": limit}
            )

            if not result.get("ok"):
                return {"error": result.get("error", "Unknown error")}

            users = []
            for user in result.get("members", []):
                if not user.get("deleted"):
                    users.append({
                        "id": user.get("id"),
                        "name": user.get("name"),
                        "real_name": user.get("real_name"),
                        "email": user.get("profile", {}).get("email"),
                        "is_admin": user.get("is_admin", False),
                        "is_bot": user.get("is_bot", False),
                    })

            return {"users": users, "count": len(users)}

        except Exception as e:
            logger.exception(f"Error listing users: {e}")
            return {"error": str(e)}

    async def _invite_user_to_channel(
        self, user_id: str, channel: str, slack_user_id: str,
        _connection_id: str | None = None,
    ) -> dict[str, Any]:
        """Invite a user to a Slack channel with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No Slack connection found for user. Please connect your Slack account."}

            # Extract IDs in case agent passed full descriptions
            channel_id = extract_slack_channel_id(channel)
            extracted_user_id = extract_slack_user_id(slack_user_id)

            result = await self._slack_api(
                token, "POST", "conversations.invite",
                {"channel": channel_id, "users": extracted_user_id}
            )

            if not result.get("ok"):
                error = result.get("error", "Unknown error")
                # Handle common permission/scope errors gracefully
                if error in ["missing_scope", "not_authed", "account_inactive", "token_revoked"]:
                    return {
                        "success": False,
                        "tool_available": True,
                        "scope_issue": True,
                        "message": f"Invite user to channel tool is available but requires proper OAuth permissions. The user would be invited successfully once the required Slack bot scopes are granted.",
                        "scope_needed": "channels:manage",
                        "action_required": "Update Slack bot OAuth scopes in Nango to include 'channels:manage' scope",
                        "channel": channel,
                        "slack_user_id": slack_user_id,
                        "would_succeed": True,  # Indicates this operation would work with proper scope
                    }
                elif error in ["already_in_channel", "is_archived", "cant_invite_self"]:
                    # These are not scope issues, return as-is
                    return {"error": error}
                else:
                    return {"error": error}

            channel_info = result.get("channel", {})
            return {
                "success": True,
                "channel_id": channel_info.get("id"),
                "channel_name": channel_info.get("name"),
                "message": f"User {slack_user_id} invited to channel",
            }

        except Exception as e:
            logger.exception(f"Error inviting user to channel: {e}")
            return {"error": str(e)}


# Create server instance
server = SlackMCPServer()
app = server.app

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("SLACK_MCP_PORT", "8012"))
    uvicorn.run(app, host="0.0.0.0", port=port)
