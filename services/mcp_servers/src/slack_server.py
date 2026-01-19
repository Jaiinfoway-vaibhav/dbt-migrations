"""Slack MCP Server - Access Slack via Nango OAuth."""

import logging
import os
from typing import Any

import httpx

from .base import BaseMCPServer, create_tool_schema
from .nango_client import get_connection_credentials

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

SLACK_API_BASE = "https://slack.com/api"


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
                description="List all Slack channels the user has access to",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "exclude_archived": {"type": "boolean", "description": "Exclude archived channels", "default": True},
                    "limit": {"type": "integer", "description": "Maximum number of channels", "default": 100},
                },
                required=["user_id"],
            ),
            create_tool_schema(
                name="get_channel_history",
                description="Get message history from a Slack channel",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "channel": {"type": "string", "description": "Channel ID"},
                    "limit": {"type": "integer", "description": "Number of messages to fetch", "default": 20},
                },
                required=["user_id", "channel"],
            ),
            create_tool_schema(
                name="send_message",
                description="Send a message to a Slack channel",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "channel": {"type": "string", "description": "Channel ID or name"},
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
                description="Get information about a Slack user",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "slack_user_id": {"type": "string", "description": "Slack user ID to look up"},
                },
                required=["user_id", "slack_user_id"],
            ),
            create_tool_schema(
                name="list_users",
                description="List all users in the Slack workspace",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "limit": {"type": "integer", "description": "Maximum number of users", "default": 100},
                },
                required=["user_id"],
            ),
        ]

    async def handle_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Route tool calls to appropriate handlers."""
        handlers = {
            "list_channels": self._list_channels,
            "get_channel_history": self._get_channel_history,
            "send_message": self._send_message,
            "search_messages": self._search_messages,
            "get_user_info": self._get_user_info,
            "list_users": self._list_users,
        }

        handler = handlers.get(tool_name)
        if handler:
            return await handler(**arguments)
        return {"error": f"Unknown tool: {tool_name}"}

    async def _get_token(self, user_id: str) -> str | None:
        """Get Slack access token for user."""
        credentials = await get_connection_credentials("slack", user_id)
        if not credentials:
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
        self, user_id: str, exclude_archived: bool = True, limit: int = 100
    ) -> dict[str, Any]:
        """List Slack channels."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Slack connection found for user"}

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
        self, user_id: str, channel: str, limit: int = 20
    ) -> dict[str, Any]:
        """Get channel message history."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Slack connection found for user"}

            result = await self._slack_api(
                token, "GET", "conversations.history",
                {"channel": channel, "limit": limit}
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
        self, user_id: str, channel: str, text: str, thread_ts: str | None = None
    ) -> dict[str, Any]:
        """Send a message to a channel."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Slack connection found for user"}

            data = {"channel": channel, "text": text}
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
        self, user_id: str, query: str, count: int = 20
    ) -> dict[str, Any]:
        """Search for messages."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Slack connection found for user"}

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

    async def _get_user_info(self, user_id: str, slack_user_id: str) -> dict[str, Any]:
        """Get user information."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Slack connection found for user"}

            result = await self._slack_api(
                token, "GET", "users.info",
                {"user": slack_user_id}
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

    async def _list_users(self, user_id: str, limit: int = 100) -> dict[str, Any]:
        """List workspace users."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Slack connection found for user"}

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


# Create server instance
server = SlackMCPServer()
app = server.app

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("SLACK_MCP_PORT", "8012"))
    uvicorn.run(app, host="0.0.0.0", port=port)
