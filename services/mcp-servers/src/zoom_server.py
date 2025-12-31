"""Zoom MCP Server - Access Zoom via Nango OAuth."""

import logging
import os
from typing import Any

import httpx

from .base import BaseMCPServer, create_tool_schema
from .nango_client import get_connection_credentials

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

ZOOM_API_BASE = "https://api.zoom.us/v2"


class ZoomMCPServer(BaseMCPServer):
    """MCP Server for Zoom operations via Nango OAuth."""

    name = "zoom-mcp"
    description = "Zoom integration MCP server - meetings, recordings, users"
    version = "1.0.0"

    @property
    def tools(self) -> list[dict[str, Any]]:
        return [
            create_tool_schema(
                name="list_meetings",
                description="List scheduled and upcoming meetings",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "type": {"type": "string", "enum": ["scheduled", "live", "upcoming"], "default": "scheduled"},
                    "page_size": {"type": "integer", "default": 30},
                },
                required=["user_id"],
            ),
            create_tool_schema(
                name="get_meeting",
                description="Get meeting details",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "meeting_id": {"type": "string", "description": "Meeting ID"},
                },
                required=["user_id", "meeting_id"],
            ),
            create_tool_schema(
                name="create_meeting",
                description="Create a new meeting",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "topic": {"type": "string", "description": "Meeting topic"},
                    "type": {"type": "integer", "description": "1=instant, 2=scheduled, 3=recurring no fixed time, 8=recurring fixed time", "default": 2},
                    "start_time": {"type": "string", "description": "Start time in ISO 8601 format (for scheduled meetings)"},
                    "duration": {"type": "integer", "description": "Duration in minutes"},
                    "timezone": {"type": "string", "description": "Timezone (e.g., 'America/New_York')"},
                    "agenda": {"type": "string", "description": "Meeting agenda"},
                },
                required=["user_id", "topic"],
            ),
            create_tool_schema(
                name="list_recordings",
                description="List cloud recordings",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "from_date": {"type": "string", "description": "Start date (YYYY-MM-DD)"},
                    "to_date": {"type": "string", "description": "End date (YYYY-MM-DD)"},
                },
                required=["user_id"],
            ),
            create_tool_schema(
                name="get_recording",
                description="Get recording details for a meeting",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "meeting_id": {"type": "string", "description": "Meeting ID"},
                },
                required=["user_id", "meeting_id"],
            ),
            create_tool_schema(
                name="get_user_profile",
                description="Get the authenticated user's Zoom profile",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                },
                required=["user_id"],
            ),
            create_tool_schema(
                name="list_past_meetings",
                description="List past meetings",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "from_date": {"type": "string", "description": "Start date (YYYY-MM-DD)"},
                    "to_date": {"type": "string", "description": "End date (YYYY-MM-DD)"},
                    "page_size": {"type": "integer", "default": 30},
                },
                required=["user_id"],
            ),
        ]

    async def handle_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Route tool calls to appropriate handlers."""
        handlers = {
            "list_meetings": self._list_meetings,
            "get_meeting": self._get_meeting,
            "create_meeting": self._create_meeting,
            "list_recordings": self._list_recordings,
            "get_recording": self._get_recording,
            "get_user_profile": self._get_user_profile,
            "list_past_meetings": self._list_past_meetings,
        }

        handler = handlers.get(tool_name)
        if handler:
            return await handler(**arguments)
        return {"error": f"Unknown tool: {tool_name}"}

    async def _get_token(self, user_id: str) -> str | None:
        """Get Zoom access token for user."""
        credentials = await get_connection_credentials("zoom", user_id)
        if not credentials:
            return None
        return credentials.get("access_token")

    async def _zoom_api(
        self, token: str, method: str, endpoint: str, data: dict | None = None, params: dict | None = None
    ) -> dict[str, Any]:
        """Make Zoom API request."""
        async with httpx.AsyncClient() as client:
            headers = {"Authorization": f"Bearer {token}"}

            if method == "GET":
                response = await client.get(
                    f"{ZOOM_API_BASE}/{endpoint}",
                    headers=headers,
                    params=params,
                )
            else:
                response = await client.post(
                    f"{ZOOM_API_BASE}/{endpoint}",
                    headers=headers,
                    json=data,
                )
            response.raise_for_status()
            return response.json()

    async def _list_meetings(
        self, user_id: str, type: str = "scheduled", page_size: int = 30
    ) -> dict[str, Any]:
        """List meetings."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Zoom connection found for user"}

            result = await self._zoom_api(
                token, "GET", "users/me/meetings",
                params={"type": type, "page_size": page_size}
            )

            meetings = []
            for meeting in result.get("meetings", []):
                meetings.append({
                    "id": meeting.get("id"),
                    "uuid": meeting.get("uuid"),
                    "topic": meeting.get("topic"),
                    "type": meeting.get("type"),
                    "start_time": meeting.get("start_time"),
                    "duration": meeting.get("duration"),
                    "timezone": meeting.get("timezone"),
                    "join_url": meeting.get("join_url"),
                })

            return {"meetings": meetings, "count": len(meetings)}

        except Exception as e:
            logger.exception(f"Error listing meetings: {e}")
            return {"error": str(e)}

    async def _get_meeting(self, user_id: str, meeting_id: str) -> dict[str, Any]:
        """Get meeting details."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Zoom connection found for user"}

            result = await self._zoom_api(token, "GET", f"meetings/{meeting_id}")

            return {
                "id": result.get("id"),
                "uuid": result.get("uuid"),
                "topic": result.get("topic"),
                "type": result.get("type"),
                "status": result.get("status"),
                "start_time": result.get("start_time"),
                "duration": result.get("duration"),
                "timezone": result.get("timezone"),
                "agenda": result.get("agenda"),
                "join_url": result.get("join_url"),
                "password": result.get("password"),
                "host_email": result.get("host_email"),
                "settings": {
                    "host_video": result.get("settings", {}).get("host_video"),
                    "participant_video": result.get("settings", {}).get("participant_video"),
                    "mute_upon_entry": result.get("settings", {}).get("mute_upon_entry"),
                    "auto_recording": result.get("settings", {}).get("auto_recording"),
                },
            }

        except Exception as e:
            logger.exception(f"Error getting meeting: {e}")
            return {"error": str(e)}

    async def _create_meeting(
        self, user_id: str, topic: str, type: int = 2,
        start_time: str | None = None, duration: int | None = None,
        timezone: str | None = None, agenda: str | None = None
    ) -> dict[str, Any]:
        """Create a meeting."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Zoom connection found for user"}

            data = {"topic": topic, "type": type}
            if start_time:
                data["start_time"] = start_time
            if duration:
                data["duration"] = duration
            if timezone:
                data["timezone"] = timezone
            if agenda:
                data["agenda"] = agenda

            result = await self._zoom_api(token, "POST", "users/me/meetings", data=data)

            return {
                "success": True,
                "id": result.get("id"),
                "topic": result.get("topic"),
                "start_time": result.get("start_time"),
                "join_url": result.get("join_url"),
                "password": result.get("password"),
            }

        except Exception as e:
            logger.exception(f"Error creating meeting: {e}")
            return {"error": str(e)}

    async def _list_recordings(
        self, user_id: str, from_date: str | None = None, to_date: str | None = None
    ) -> dict[str, Any]:
        """List cloud recordings."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Zoom connection found for user"}

            params = {}
            if from_date:
                params["from"] = from_date
            if to_date:
                params["to"] = to_date

            result = await self._zoom_api(token, "GET", "users/me/recordings", params=params)

            recordings = []
            for meeting in result.get("meetings", []):
                for rec in meeting.get("recording_files", []):
                    recordings.append({
                        "meeting_id": meeting.get("id"),
                        "topic": meeting.get("topic"),
                        "start_time": meeting.get("start_time"),
                        "recording_id": rec.get("id"),
                        "recording_type": rec.get("recording_type"),
                        "file_type": rec.get("file_type"),
                        "file_size": rec.get("file_size"),
                        "play_url": rec.get("play_url"),
                        "download_url": rec.get("download_url"),
                    })

            return {"recordings": recordings, "count": len(recordings)}

        except Exception as e:
            logger.exception(f"Error listing recordings: {e}")
            return {"error": str(e)}

    async def _get_recording(self, user_id: str, meeting_id: str) -> dict[str, Any]:
        """Get recording for a meeting."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Zoom connection found for user"}

            result = await self._zoom_api(token, "GET", f"meetings/{meeting_id}/recordings")

            files = []
            for rec in result.get("recording_files", []):
                files.append({
                    "id": rec.get("id"),
                    "recording_type": rec.get("recording_type"),
                    "file_type": rec.get("file_type"),
                    "file_size": rec.get("file_size"),
                    "play_url": rec.get("play_url"),
                    "download_url": rec.get("download_url"),
                    "status": rec.get("status"),
                })

            return {
                "meeting_id": result.get("id"),
                "topic": result.get("topic"),
                "start_time": result.get("start_time"),
                "duration": result.get("duration"),
                "total_size": result.get("total_size"),
                "recording_files": files,
            }

        except Exception as e:
            logger.exception(f"Error getting recording: {e}")
            return {"error": str(e)}

    async def _get_user_profile(self, user_id: str) -> dict[str, Any]:
        """Get user profile."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Zoom connection found for user"}

            result = await self._zoom_api(token, "GET", "users/me")

            return {
                "id": result.get("id"),
                "email": result.get("email"),
                "first_name": result.get("first_name"),
                "last_name": result.get("last_name"),
                "type": result.get("type"),
                "pmi": result.get("pmi"),
                "timezone": result.get("timezone"),
                "dept": result.get("dept"),
                "created_at": result.get("created_at"),
                "last_login_time": result.get("last_login_time"),
                "pic_url": result.get("pic_url"),
            }

        except Exception as e:
            logger.exception(f"Error getting user profile: {e}")
            return {"error": str(e)}

    async def _list_past_meetings(
        self, user_id: str, from_date: str | None = None, to_date: str | None = None, page_size: int = 30
    ) -> dict[str, Any]:
        """List past meetings."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Zoom connection found for user"}

            params = {"page_size": page_size}
            if from_date:
                params["from"] = from_date
            if to_date:
                params["to"] = to_date

            result = await self._zoom_api(
                token, "GET", "users/me/meetings",
                params={**params, "type": "previous_meetings"}
            )

            meetings = []
            for meeting in result.get("meetings", []):
                meetings.append({
                    "id": meeting.get("id"),
                    "uuid": meeting.get("uuid"),
                    "topic": meeting.get("topic"),
                    "start_time": meeting.get("start_time"),
                    "duration": meeting.get("duration"),
                    "participants_count": meeting.get("participants_count"),
                })

            return {"meetings": meetings, "count": len(meetings)}

        except Exception as e:
            logger.exception(f"Error listing past meetings: {e}")
            return {"error": str(e)}


# Create server instance
server = ZoomMCPServer()
app = server.app

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("ZOOM_MCP_PORT", "8018"))
    uvicorn.run(app, host="0.0.0.0", port=port)
