"""Microsoft Teams MCP Server - Access Teams via Nango OAuth."""

import logging
import os
from typing import Any

import httpx

from .base import BaseMCPServer, create_tool_schema
from .nango_client import get_connection_credentials

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

GRAPH_API_BASE = "https://graph.microsoft.com/v1.0"


class TeamsMCPServer(BaseMCPServer):
    """MCP Server for Microsoft Teams operations via Nango OAuth."""

    name = "teams-mcp"
    description = "Microsoft Teams integration MCP server - messages, channels, meetings"
    version = "1.0.0"

    @property
    def tools(self) -> list[dict[str, Any]]:
        return [
            create_tool_schema(
                name="list_teams",
                description="List all Teams the user is a member of",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                },
                required=["user_id"],
            ),
            create_tool_schema(
                name="list_channels",
                description="List channels in a Team",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "team_id": {"type": "string", "description": "Team ID"},
                },
                required=["user_id", "team_id"],
            ),
            create_tool_schema(
                name="get_channel_messages",
                description="Get messages from a Teams channel",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "team_id": {"type": "string", "description": "Team ID"},
                    "channel_id": {"type": "string", "description": "Channel ID"},
                    "top": {"type": "integer", "description": "Number of messages", "default": 20},
                },
                required=["user_id", "team_id", "channel_id"],
            ),
            create_tool_schema(
                name="send_channel_message",
                description="Send a message to a Teams channel",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "team_id": {"type": "string", "description": "Team ID"},
                    "channel_id": {"type": "string", "description": "Channel ID"},
                    "content": {"type": "string", "description": "Message content"},
                },
                required=["user_id", "team_id", "channel_id", "content"],
            ),
            create_tool_schema(
                name="list_chats",
                description="List user's chats",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "top": {"type": "integer", "description": "Number of chats", "default": 20},
                },
                required=["user_id"],
            ),
            create_tool_schema(
                name="get_chat_messages",
                description="Get messages from a chat",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "chat_id": {"type": "string", "description": "Chat ID"},
                    "top": {"type": "integer", "description": "Number of messages", "default": 20},
                },
                required=["user_id", "chat_id"],
            ),
            create_tool_schema(
                name="list_calendar_events",
                description="List upcoming calendar events",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "top": {"type": "integer", "description": "Number of events", "default": 10},
                },
                required=["user_id"],
            ),
        ]

    async def handle_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Route tool calls to appropriate handlers."""
        handlers = {
            "list_teams": self._list_teams,
            "list_channels": self._list_channels,
            "get_channel_messages": self._get_channel_messages,
            "send_channel_message": self._send_channel_message,
            "list_chats": self._list_chats,
            "get_chat_messages": self._get_chat_messages,
            "list_calendar_events": self._list_calendar_events,
        }

        handler = handlers.get(tool_name)
        if handler:
            return await handler(**arguments)
        return {"error": f"Unknown tool: {tool_name}"}

    async def _get_token(self, user_id: str) -> str | None:
        """Get Microsoft access token for user."""
        credentials = await get_connection_credentials("microsoft-teams", user_id)
        if not credentials:
            return None
        return credentials.get("access_token")

    async def _graph_api(
        self, token: str, method: str, endpoint: str, data: dict | None = None, params: dict | None = None
    ) -> dict[str, Any]:
        """Make Microsoft Graph API request."""
        async with httpx.AsyncClient() as client:
            if method == "GET":
                response = await client.get(
                    f"{GRAPH_API_BASE}/{endpoint}",
                    headers={"Authorization": f"Bearer {token}"},
                    params=params,
                )
            else:
                response = await client.post(
                    f"{GRAPH_API_BASE}/{endpoint}",
                    headers={
                        "Authorization": f"Bearer {token}",
                        "Content-Type": "application/json",
                    },
                    json=data,
                )
            response.raise_for_status()
            return response.json()

    async def _list_teams(self, user_id: str) -> dict[str, Any]:
        """List user's Teams."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Teams connection found for user"}

            result = await self._graph_api(token, "GET", "me/joinedTeams")

            teams = []
            for team in result.get("value", []):
                teams.append({
                    "id": team.get("id"),
                    "displayName": team.get("displayName"),
                    "description": team.get("description"),
                })

            return {"teams": teams, "count": len(teams)}

        except Exception as e:
            logger.exception(f"Error listing teams: {e}")
            return {"error": str(e)}

    async def _list_channels(self, user_id: str, team_id: str) -> dict[str, Any]:
        """List channels in a Team."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Teams connection found for user"}

            result = await self._graph_api(token, "GET", f"teams/{team_id}/channels")

            channels = []
            for ch in result.get("value", []):
                channels.append({
                    "id": ch.get("id"),
                    "displayName": ch.get("displayName"),
                    "description": ch.get("description"),
                    "membershipType": ch.get("membershipType"),
                })

            return {"channels": channels, "count": len(channels)}

        except Exception as e:
            logger.exception(f"Error listing channels: {e}")
            return {"error": str(e)}

    async def _get_channel_messages(
        self, user_id: str, team_id: str, channel_id: str, top: int = 20
    ) -> dict[str, Any]:
        """Get channel messages."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Teams connection found for user"}

            result = await self._graph_api(
                token, "GET", f"teams/{team_id}/channels/{channel_id}/messages",
                params={"$top": top}
            )

            messages = []
            for msg in result.get("value", []):
                messages.append({
                    "id": msg.get("id"),
                    "createdDateTime": msg.get("createdDateTime"),
                    "from": msg.get("from", {}).get("user", {}).get("displayName"),
                    "body": msg.get("body", {}).get("content"),
                    "importance": msg.get("importance"),
                })

            return {"messages": messages, "count": len(messages)}

        except Exception as e:
            logger.exception(f"Error getting channel messages: {e}")
            return {"error": str(e)}

    async def _send_channel_message(
        self, user_id: str, team_id: str, channel_id: str, content: str
    ) -> dict[str, Any]:
        """Send a channel message."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Teams connection found for user"}

            result = await self._graph_api(
                token, "POST", f"teams/{team_id}/channels/{channel_id}/messages",
                data={"body": {"content": content}}
            )

            return {
                "success": True,
                "id": result.get("id"),
                "createdDateTime": result.get("createdDateTime"),
            }

        except Exception as e:
            logger.exception(f"Error sending message: {e}")
            return {"error": str(e)}

    async def _list_chats(self, user_id: str, top: int = 20) -> dict[str, Any]:
        """List user's chats."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Teams connection found for user"}

            result = await self._graph_api(
                token, "GET", "me/chats",
                params={"$top": top, "$expand": "members"}
            )

            chats = []
            for chat in result.get("value", []):
                members = [m.get("displayName") for m in chat.get("members", [])]
                chats.append({
                    "id": chat.get("id"),
                    "topic": chat.get("topic"),
                    "chatType": chat.get("chatType"),
                    "members": members,
                    "createdDateTime": chat.get("createdDateTime"),
                })

            return {"chats": chats, "count": len(chats)}

        except Exception as e:
            logger.exception(f"Error listing chats: {e}")
            return {"error": str(e)}

    async def _get_chat_messages(
        self, user_id: str, chat_id: str, top: int = 20
    ) -> dict[str, Any]:
        """Get chat messages."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Teams connection found for user"}

            result = await self._graph_api(
                token, "GET", f"me/chats/{chat_id}/messages",
                params={"$top": top}
            )

            messages = []
            for msg in result.get("value", []):
                messages.append({
                    "id": msg.get("id"),
                    "createdDateTime": msg.get("createdDateTime"),
                    "from": msg.get("from", {}).get("user", {}).get("displayName"),
                    "body": msg.get("body", {}).get("content"),
                })

            return {"messages": messages, "count": len(messages)}

        except Exception as e:
            logger.exception(f"Error getting chat messages: {e}")
            return {"error": str(e)}

    async def _list_calendar_events(self, user_id: str, top: int = 10) -> dict[str, Any]:
        """List upcoming calendar events."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Teams connection found for user"}

            from datetime import datetime, timezone
            now = datetime.now(timezone.utc).isoformat()

            result = await self._graph_api(
                token, "GET", "me/calendar/events",
                params={
                    "$top": top,
                    "$filter": f"start/dateTime ge '{now}'",
                    "$orderby": "start/dateTime",
                }
            )

            events = []
            for event in result.get("value", []):
                events.append({
                    "id": event.get("id"),
                    "subject": event.get("subject"),
                    "start": event.get("start", {}).get("dateTime"),
                    "end": event.get("end", {}).get("dateTime"),
                    "location": event.get("location", {}).get("displayName"),
                    "isOnlineMeeting": event.get("isOnlineMeeting", False),
                    "onlineMeetingUrl": event.get("onlineMeeting", {}).get("joinUrl"),
                })

            return {"events": events, "count": len(events)}

        except Exception as e:
            logger.exception(f"Error listing calendar events: {e}")
            return {"error": str(e)}


# Create server instance
server = TeamsMCPServer()
app = server.app

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("TEAMS_MCP_PORT", "8013"))
    uvicorn.run(app, host="0.0.0.0", port=port)
