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
                description="List scheduled and upcoming meetings. Supports date range filtering for conflict checking. Use from_date and to_date parameters (YYYY-MM-DD format) to filter meetings within a specific date range. Both from_date and to_date must be provided together if using date filtering. REQUIRED: 'user_id'. OPTIONAL: 'type' (scheduled/live/upcoming, default: scheduled), 'from_date' (start date for filtering), 'to_date' (end date for filtering), 'page_size' (default: 30, max: 300).",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "type": {"type": "string", "enum": ["scheduled", "live", "upcoming"], "description": "Meeting type filter: 'scheduled' for future scheduled meetings, 'live' for currently ongoing meetings, 'upcoming' for meetings starting soon. Default: scheduled", "default": "scheduled"},
                    "from_date": {"type": "string", "description": "Start date for filtering meetings (YYYY-MM-DD format). Must be provided together with to_date if using date filtering. Use this to check for conflicts within a date range."},
                    "to_date": {"type": "string", "description": "End date for filtering meetings (YYYY-MM-DD format). Must be provided together with from_date if using date filtering. Use this to check for conflicts within a date range."},
                    "page_size": {"type": "integer", "description": "Number of results per page (default: 30, maximum: 300)", "default": 30},
                },
                required=["user_id"],
            ),
            create_tool_schema(
                name="get_meeting",
                description="Get complete meeting details including topic, start time, duration, timezone, agenda, join URL, password, host information, and meeting settings (video, audio, recording settings). REQUIRED: 'user_id', 'meeting_id' (the meeting number or UUID).",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "meeting_id": {"type": "string", "description": "Meeting ID (meeting number or UUID). Get this from list_meetings results."},
                },
                required=["user_id", "meeting_id"],
            ),
            create_tool_schema(
                name="create_meeting",
                description="Create a new Zoom meeting. Returns meeting ID, topic, start time, join URL, and password. REQUIRED: 'user_id', 'topic'. OPTIONAL: 'type' (1=instant, 2=scheduled, 3=recurring no fixed time, 8=recurring fixed time, default: 2), 'start_time' (ISO 8601 format like '2026-01-21T10:00:00Z' for scheduled meetings), 'duration' (minutes), 'timezone' (e.g., 'America/New_York', 'Asia/Calcutta'), 'agenda' (meeting description).",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "topic": {"type": "string", "description": "REQUIRED: Meeting topic/subject"},
                    "type": {"type": "integer", "description": "Meeting type: 1=instant, 2=scheduled, 3=recurring no fixed time, 8=recurring fixed time. Default: 2 (scheduled)", "default": 2},
                    "start_time": {"type": "string", "description": "Start time in ISO 8601 format (e.g., '2026-01-21T10:00:00Z'). Required for scheduled meetings (type=2 or 8)."},
                    "duration": {"type": "integer", "description": "Meeting duration in minutes"},
                    "timezone": {"type": "string", "description": "Timezone for the meeting (e.g., 'America/New_York', 'Asia/Calcutta', 'Europe/London'). Use IANA timezone database names."},
                    "agenda": {"type": "string", "description": "Meeting agenda/description"},
                },
                required=["user_id", "topic"],
            ),
            create_tool_schema(
                name="list_recordings",
                description="List cloud recordings for the authenticated user. IMPORTANT: Date range between from_date and to_date must not exceed 1 month (30 days). If you need recordings for a longer period, make multiple calls with 1-month date ranges. REQUIRED: 'user_id'. OPTIONAL: 'from_date' (YYYY-MM-DD format, start date), 'to_date' (YYYY-MM-DD format, end date). If dates are not provided, returns recent recordings. Note: Requires Pro or higher Zoom plan with Cloud Recording enabled.",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "from_date": {"type": "string", "description": "Start date in YYYY-MM-DD format. Date range between from_date and to_date must not exceed 1 month (30 days)."},
                    "to_date": {"type": "string", "description": "End date in YYYY-MM-DD format. Date range between from_date and to_date must not exceed 1 month (30 days)."},
                },
                required=["user_id"],
            ),
            create_tool_schema(
                name="get_recording",
                description="Get recording details for a specific meeting. Returns all recording files (video, audio, transcript) with download URLs, file sizes, and recording types. REQUIRED: 'user_id', 'meeting_id' (the meeting number or UUID). Note: Only works for meetings that were recorded to the cloud.",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "meeting_id": {"type": "string", "description": "Meeting ID (meeting number or UUID). Get this from list_past_meetings or list_recordings results."},
                },
                required=["user_id", "meeting_id"],
            ),
            create_tool_schema(
                name="get_user_profile",
                description="Get the authenticated user's Zoom profile information including email, name, account type, timezone, department, and profile picture URL. Use this to discover the user's timezone for scheduling meetings. REQUIRED: 'user_id'.",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                },
                required=["user_id"],
            ),
            create_tool_schema(
                name="list_past_meetings",
                description="List past/previous meetings that have already occurred. Returns meeting ID, topic, start time, duration, and participant count. Use this to get meeting IDs for getting recordings or attendance data. REQUIRED: 'user_id'. OPTIONAL: 'from_date' (YYYY-MM-DD format), 'to_date' (YYYY-MM-DD format), 'page_size' (default: 30, max: 300).",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "from_date": {"type": "string", "description": "Start date in YYYY-MM-DD format for filtering past meetings"},
                    "to_date": {"type": "string", "description": "End date in YYYY-MM-DD format for filtering past meetings"},
                    "page_size": {"type": "integer", "description": "Number of results per page (default: 30, maximum: 300)", "default": 30},
                },
                required=["user_id"],
            ),
            create_tool_schema(
                name="get_meeting_attendance",
                description="Get per-user attendance data for a past meeting. Returns participant join/leave times, names, and emails. This is useful for calculating attendance metrics and generating meeting reports. REQUIRED: 'user_id', 'meeting_id' (the meeting UUID, not the meeting number). Note: This requires account-level permissions and may not be available for all Zoom accounts.",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "meeting_id": {"type": "string", "description": "Meeting UUID (not meeting number). Get this from list_past_meetings or get_meeting."},
                },
                required=["user_id", "meeting_id"],
            ),
            create_tool_schema(
                name="get_meeting_transcript",
                description="Get meeting transcript if available. Transcripts are only available for meetings that were recorded to the cloud with audio transcription enabled. Returns transcript text and optionally participant-labeled transcripts. REQUIRED: 'user_id', 'meeting_id'. OPTIONAL: 'include_participant_labels' (default: false) to get transcripts labeled by speaker.",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "meeting_id": {"type": "string", "description": "Meeting ID"},
                    "include_participant_labels": {"type": "boolean", "description": "Whether to include participant labels in transcript (default: false)", "default": False},
                },
                required=["user_id", "meeting_id"],
            ),
            create_tool_schema(
                name="update_meeting_participants",
                description="Add or remove participants from a scheduled meeting. NOTE: Zoom API has limited support for direct participant management. This tool provides guidance on how to invite participants (typically via email or meeting invitation). For adding participants, use send_email or send_message tools to send meeting invitations. REQUIRED: 'user_id', 'meeting_id', 'action' (add/remove), 'participants' (list of email addresses).",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "meeting_id": {"type": "string", "description": "Meeting ID (meeting number or UUID). Get this from list_meetings or create_meeting results."},
                    "action": {"type": "string", "enum": ["add", "remove"], "description": "Action to perform: 'add' to invite participants, 'remove' to remove participants"},
                    "participants": {"type": "array", "items": {"type": "string"}, "description": "List of participant email addresses to add or remove"},
                },
                required=["user_id", "meeting_id", "action", "participants"],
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
            "get_meeting_attendance": self._get_meeting_attendance,
            "get_meeting_transcript": self._get_meeting_transcript,
            "update_meeting_participants": self._update_meeting_participants,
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
            elif method == "POST":
                response = await client.post(
                    f"{ZOOM_API_BASE}/{endpoint}",
                    headers=headers,
                    json=data,
                )
            elif method == "PATCH":
                response = await client.patch(
                    f"{ZOOM_API_BASE}/{endpoint}",
                    headers=headers,
                    json=data,
                )
            else:
                response = await client.request(
                    method=method,
                    url=f"{ZOOM_API_BASE}/{endpoint}",
                    headers=headers,
                    json=data,
                    params=params,
                )
            response.raise_for_status()
            return response.json()

    async def _list_meetings(
        self, user_id: str, type: str = "scheduled", page_size: int = 30,
        from_date: str | None = None, to_date: str | None = None
    ) -> dict[str, Any]:
        """List meetings with optional date range filtering."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Zoom connection found for user"}

            params = {"type": type, "page_size": page_size}
            if from_date:
                params["from"] = from_date
            if to_date:
                params["to"] = to_date

            result = await self._zoom_api(
                token, "GET", "users/me/meetings",
                params=params
            )

            meetings = []
            for meeting in result.get("meetings", []):
                meeting_start = meeting.get("start_time")
                # Filter by date range if provided (client-side filtering for exact match)
                if from_date or to_date:
                    if meeting_start:
                        try:
                            from datetime import datetime
                            meeting_dt = datetime.fromisoformat(meeting_start.replace("Z", "+00:00"))
                            if from_date:
                                from_dt = datetime.fromisoformat(from_date)
                                if meeting_dt.date() < from_dt.date():
                                    continue
                            if to_date:
                                to_dt = datetime.fromisoformat(to_date)
                                if meeting_dt.date() > to_dt.date():
                                    continue
                        except Exception:
                            # If date parsing fails, include the meeting anyway
                            pass
                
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

            # Validate date range (Zoom API requires max 1 month range)
            # Note: Zoom API is strict - maximum 30 days, and both dates must be provided together
            if from_date or to_date:
                if not (from_date and to_date):
                    return {
                        "error": "Both from_date and to_date must be provided together, or neither should be provided.",
                        "suggestion": "Provide both dates for date filtering, or omit both to get recent recordings."
                    }
                
                try:
                    from datetime import datetime
                    from_dt = datetime.strptime(from_date, "%Y-%m-%d")
                    to_dt = datetime.strptime(to_date, "%Y-%m-%d")
                    days_diff = (to_dt - from_dt).days
                    
                    if days_diff < 0:
                        return {"error": "from_date must be before or equal to to_date"}
                    # Zoom API allows up to 30 days, but be conservative and allow 29 to avoid edge cases
                    if days_diff > 29:
                        return {
                            "error": f"Date range exceeds 1 month limit. Current range: {days_diff} days. Maximum allowed: 30 days (recommended: 29 days to avoid edge cases).",
                            "suggestion": "Split the date range into multiple 1-month periods (max 29 days each) and make separate API calls."
                        }
                except ValueError as e:
                    return {"error": f"Invalid date format. Use YYYY-MM-DD format. Error: {str(e)}"}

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

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 400:
                try:
                    error_data = e.response.json()
                    error_message = error_data.get("message", "") or error_data.get("error", "") or e.response.text
                except Exception:
                    error_message = e.response.text
                
                # Check if it's a date range issue
                error_lower = error_message.lower()
                if any(keyword in error_lower for keyword in ["date", "range", "month", "30", "invalid"]):
                    return {
                        "error": f"Invalid date range or date format. Zoom API requires date range to be maximum 1 month (30 days).",
                        "suggestion": "Split the date range into multiple 1-month periods (max 30 days each) and make separate API calls. Ensure dates are in YYYY-MM-DD format.",
                        "details": error_message,
                        "provided_dates": {"from_date": from_date, "to_date": to_date}
                    }
                return {
                    "error": f"Bad request: {error_message}",
                    "suggestion": "Check that date format is YYYY-MM-DD and date range does not exceed 30 days. If only one date is provided, ensure it's valid.",
                    "provided_dates": {"from_date": from_date, "to_date": to_date}
                }
            logger.exception(f"Error listing recordings: {e}")
            return {"error": str(e)}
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

    async def _get_meeting_attendance(self, user_id: str, meeting_id: str) -> dict[str, Any]:
        """Get per-user attendance data for a past meeting."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Zoom connection found for user"}

            # Use report API for attendance data
            # Note: This requires account-level permissions (report:read:admin scope)
            result = await self._zoom_api(
                token, "GET", f"report/meetings/{meeting_id}/participants"
            )

            participants = []
            for participant in result.get("participants", []):
                participants.append({
                    "id": participant.get("id"),
                    "name": participant.get("name"),
                    "email": participant.get("user_email"),
                    "join_time": participant.get("join_time"),
                    "leave_time": participant.get("leave_time"),
                    "duration": participant.get("duration"),
                })

            return {
                "meeting_id": meeting_id,
                "participants": participants,
                "total_participants": len(participants),
            }

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 403:
                return {
                    "error": "Insufficient permissions. Meeting attendance requires account-level permissions (report:read:admin scope).",
                    "scope_issue": True,
                    "suggestion": "This feature requires a Pro or higher Zoom plan and account-level app permissions."
                }
            logger.exception(f"Error getting meeting attendance: {e}")
            return {"error": str(e)}
        except Exception as e:
            logger.exception(f"Error getting meeting attendance: {e}")
            return {"error": str(e)}

    async def _get_meeting_transcript(self, user_id: str, meeting_id: str, include_participant_labels: bool = False) -> dict[str, Any]:
        """Get meeting transcript if available."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Zoom connection found for user"}

            # Get recordings which may include transcripts
            result = await self._zoom_api(token, "GET", f"meetings/{meeting_id}/recordings")

            transcript_files = []
            # The recordings endpoint returns recording_files directly, not nested in meetings
            recording_files = result.get("recording_files", [])
            
            for rec_file in recording_files:
                file_type = rec_file.get("file_type", "").upper()
                if file_type in ["TRANSCRIPT", "CC", "VTT"]:
                    transcript_files.append({
                        "id": rec_file.get("id"),
                        "file_type": rec_file.get("file_type"),
                        "file_size": rec_file.get("file_size"),
                        "download_url": rec_file.get("download_url"),
                        "recording_type": rec_file.get("recording_type"),
                    })

            if not transcript_files:
                return {
                    "error": "No transcript available for this meeting",
                    "suggestion": "Transcripts are only available for meetings that were recorded to the cloud with audio transcription enabled. Check that the meeting was recorded and transcription was enabled."
                }

            # If participant labels requested, try to get participant audio array
            transcript_data = {
                "meeting_id": meeting_id,
                "topic": result.get("topic"),
                "transcript_files": transcript_files,
                "count": len(transcript_files),
            }

            if include_participant_labels:
                # Note: Participant-labeled transcripts may require additional API calls
                # For now, we return the transcript files with download URLs
                transcript_data["note"] = "Use download_url to fetch transcript. Participant labels may be available in the transcript file."

            return transcript_data

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                return {
                    "error": "Meeting not found or no recordings available",
                    "suggestion": "Ensure the meeting_id is correct and the meeting was recorded to the cloud."
                }
            logger.exception(f"Error getting meeting transcript: {e}")
            return {"error": str(e)}
        except Exception as e:
            logger.exception(f"Error getting meeting transcript: {e}")
            return {"error": str(e)}

    async def _update_meeting_participants(
        self, user_id: str, meeting_id: str, action: str, participants: list[str]
    ) -> dict[str, Any]:
        """Add or remove participants from a scheduled meeting."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Zoom connection found for user"}

            if action == "add":
                # Add participants by updating meeting settings
                # Note: Zoom API doesn't have a direct "add participants" endpoint
                # We need to get current meeting, update registrants, or use alternative approach
                # For now, return structured response indicating this needs to be done via email/Slack
                return {
                    "success": True,
                    "message": f"Participants should be invited via email or meeting invitation. Zoom API doesn't support direct participant addition.",
                    "participants": participants,
                    "suggestion": "Use send_email or send_message tools to send meeting invitations to participants."
                }
            elif action == "remove":
                # Remove participants - similar limitation
                return {
                    "success": True,
                    "message": f"Participant removal should be done via Zoom web interface. Zoom API has limited support for participant management.",
                    "participants": participants,
                    "suggestion": "Use Zoom web interface to remove participants from meetings."
                }
            else:
                return {"error": f"Invalid action: {action}. Must be 'add' or 'remove'"}

        except Exception as e:
            logger.exception(f"Error updating meeting participants: {e}")
            return {"error": str(e)}


# Create server instance
server = ZoomMCPServer()
app = server.app

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("ZOOM_MCP_PORT", "8018"))
    uvicorn.run(app, host="0.0.0.0", port=port)
