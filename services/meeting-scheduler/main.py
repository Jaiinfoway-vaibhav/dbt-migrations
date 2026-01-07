"""
Meeting Scheduler Service
Schedules Zoom meetings and Google Calendar events
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import httpx
import os
from datetime import datetime, timedelta
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Meeting Scheduler Service")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# MCP Gateway URL
MCP_GATEWAY_URL = os.getenv("MCP_GATEWAY_URL", "http://localhost:8005")

# Google Calendar configuration
GOOGLE_CALENDAR_ENABLED = os.getenv("GOOGLE_CALENDAR_ENABLED", "false").lower() == "true"
GOOGLE_CREDENTIALS_PATH = os.getenv("GOOGLE_CREDENTIALS_PATH", "./credentials/google_calendar_credentials.json")

# ============================================================================
# Models
# ============================================================================

class ScheduleMeetingRequest(BaseModel):
    user_id: str
    title: str
    start_time: str  # ISO 8601 format
    duration_minutes: int
    attendees: List[str]
    description: Optional[str] = ""
    agenda: Optional[str] = ""


class CalendarEvent(BaseModel):
    title: str
    start: str  # Changed from start_time to match UI
    end: str    # Changed from end_time to match UI
    description: Optional[str] = ""
    location: Optional[str] = ""
    attendees: Optional[List[str]] = []


class BulkAddToCalendarRequest(BaseModel):
    user_id: str
    events: List[CalendarEvent]

# ============================================================================
# Google Calendar Helper Functions
# ============================================================================

def get_google_calendar_service(user_id: str):
    """Get Google Calendar service for a user"""
    try:
        from google.oauth2.credentials import Credentials
        from google.auth.transport.requests import Request
        from googleapiclient.discovery import build
        import json

        # Check if credentials file exists
        creds_file = GOOGLE_CREDENTIALS_PATH.replace('.json', f'_{user_id}.json')
        if not os.path.exists(creds_file):
            logger.warning(f"No credentials found for user {user_id}")
            return None

        # Load credentials
        with open(creds_file, 'r') as f:
            creds_data = json.load(f)

        creds = Credentials(
            token=creds_data.get('token'),
            refresh_token=creds_data.get('refresh_token'),
            token_uri=creds_data.get('token_uri'),
            client_id=creds_data.get('client_id'),
            client_secret=creds_data.get('client_secret'),
            scopes=creds_data.get('scopes')
        )

        # Refresh if expired
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())

        # Build service
        service = build('calendar', 'v3', credentials=creds)
        return service

    except Exception as e:
        logger.error(f"Error getting Google Calendar service: {str(e)}")
        return None


def create_calendar_event(service, event_data: CalendarEvent):
    """Create a single calendar event"""
    try:
        event = {
            'summary': event_data.title,
            'description': event_data.description or '',
            'start': {
                'dateTime': event_data.start,
                'timeZone': 'UTC',
            },
            'end': {
                'dateTime': event_data.end,
                'timeZone': 'UTC',
            },
        }

        if event_data.location:
            event['location'] = event_data.location

        if event_data.attendees:
            event['attendees'] = [{'email': email} for email in event_data.attendees]

        # Create event
        created_event = service.events().insert(calendarId='primary', body=event).execute()
        return created_event

    except Exception as e:
        logger.error(f"Error creating calendar event: {str(e)}")
        raise


# ============================================================================
# Fallback: Simple in-memory calendar storage (for testing without Google Calendar)
# ============================================================================

# In-memory storage for testing
_calendar_events = {}

def add_event_to_memory(user_id: str, event_data: CalendarEvent):
    """Add event to in-memory storage (fallback when Google Calendar not available)"""
    if user_id not in _calendar_events:
        _calendar_events[user_id] = []

    event = {
        'id': f'evt_{len(_calendar_events[user_id])}',
        'summary': event_data.title,
        'description': event_data.description or '',
        'start': event_data.start,
        'end': event_data.end,
        'location': event_data.location or '',
        'attendees': event_data.attendees or [],
        'created_at': datetime.utcnow().isoformat()
    }

    _calendar_events[user_id].append(event)
    logger.info(f"Added event to in-memory calendar for user {user_id}: {event_data.title}")
    return event

# ============================================================================
# API Endpoints
# ============================================================================

@app.post("/api/meeting/schedule")
async def schedule_meeting(request: ScheduleMeetingRequest):
    """Schedule a Zoom meeting"""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{MCP_GATEWAY_URL}/mcp/zoom/create_meeting",
                json={
                    "user_id": request.user_id,
                    "topic": request.title,
                    "start_time": request.start_time,
                    "duration": request.duration_minutes,
                    "agenda": request.agenda or request.description,
                    "settings": {
                        "host_video": True,
                        "participant_video": True,
                        "join_before_host": False,
                        "mute_upon_entry": False,
                        "auto_recording": "none"
                    }
                }
            )

            if response.status_code == 200:
                meeting_data = response.json()

                return {
                    "success": True,
                    "message": "Meeting scheduled successfully",
                    "meeting": {
                        "id": meeting_data.get("id"),
                        "title": request.title,
                        "start_time": request.start_time,
                        "duration_minutes": request.duration_minutes,
                        "join_url": meeting_data.get("join_url"),
                        "host_email": meeting_data.get("host_email"),
                        "attendees": request.attendees
                    }
                }
            else:
                error_detail = response.text
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Failed to schedule meeting: {error_detail}"
                )

    except httpx.HTTPError as e:
        raise HTTPException(status_code=500, detail=f"Network error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@app.post("/api/calendar/bulk-add")
async def bulk_add_to_calendar(request: BulkAddToCalendarRequest):
    """Add multiple events to Google Calendar (or in-memory calendar as fallback)"""
    try:
        added_count = 0
        failed_count = 0
        errors = []
        event_ids = []

        # Try to use Google Calendar if enabled
        service = None
        if GOOGLE_CALENDAR_ENABLED:
            try:
                service = get_google_calendar_service(request.user_id)
                if service:
                    logger.info(f"Using Google Calendar for user {request.user_id}")
            except Exception as e:
                logger.warning(f"Could not load Google Calendar, using fallback: {str(e)}")

        for event in request.events:
            try:
                if service:
                    # Use Google Calendar
                    created_event = create_calendar_event(service, event)
                    event_ids.append(created_event.get('id'))
                    added_count += 1
                    logger.info(f"Added event to Google Calendar: {event.title}")
                else:
                    # Fallback to in-memory storage
                    created_event = add_event_to_memory(request.user_id, event)
                    event_ids.append(created_event.get('id'))
                    added_count += 1

            except Exception as e:
                failed_count += 1
                error_msg = str(e)
                errors.append(f"{event.title}: {error_msg}")
                logger.error(f"Failed to add event {event.title}: {error_msg}")

        # Determine success based on whether any events were added
        success = added_count > 0

        message = f"Added {added_count} events to calendar"
        if failed_count > 0:
            message += f", {failed_count} failed"
        if not service and success:
            message += " (using in-memory storage - Google Calendar not configured)"

        return {
            "success": success,
            "message": message,
            "data": {
                "events_added": added_count,
                "events_failed": failed_count,
                "event_ids": event_ids
            },
            "errors": errors if errors else None
        }

    except Exception as e:
        logger.error(f"Bulk add error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@app.get("/api/calendar/events")
async def get_calendar_events(user_id: str):
    """Get calendar events (from in-memory storage for testing)"""
    try:
        events = _calendar_events.get(user_id, [])
        return {
            "success": True,
            "events": events,
            "count": len(events)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "meeting-scheduler",
        "port": 8013,
        "google_calendar_enabled": GOOGLE_CALENDAR_ENABLED,
        "calendar_mode": "google_calendar" if GOOGLE_CALENDAR_ENABLED else "in_memory"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8013)
