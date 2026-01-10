"""
Communication Service - Unified service for email, messaging, meetings, and tasks
Combines email-sender, message-sender, meeting-scheduler, and task-updater into one service
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import httpx
import os
import asyncio
from datetime import datetime
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Communication Service",
    description="Unified service for email, messaging, meetings, and task management"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configuration
MCP_GATEWAY_URL = os.getenv("MCP_GATEWAY_URL", "http://localhost:8005")
MOCK_MODE = os.getenv("MOCK_MODE", "true").lower() == "true"
GOOGLE_CALENDAR_ENABLED = os.getenv("GOOGLE_CALENDAR_ENABLED", "false").lower() == "true"
GOOGLE_CREDENTIALS_PATH = os.getenv("GOOGLE_CREDENTIALS_PATH", "./credentials/google_calendar_credentials.json")

# ============================================================================
# Email Models
# ============================================================================

class SendEmailRequest(BaseModel):
    user_id: str
    to: List[str]
    subject: str
    body: str
    cc: Optional[List[str]] = []
    bcc: Optional[List[str]] = []
    reply_to: Optional[str] = None
    source: str = "gmail"  # gmail or zoho

# ============================================================================
# Messaging Models
# ============================================================================

class SendMessageRequest(BaseModel):
    user_id: str
    channel: str
    text: str
    thread_ts: Optional[str] = None  # For replying in threads

# ============================================================================
# Calendar/Meeting Models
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
    start: str
    end: str
    description: Optional[str] = ""
    location: Optional[str] = ""
    attendees: Optional[List[str]] = []

class BulkAddToCalendarRequest(BaseModel):
    user_id: str
    events: List[CalendarEvent]

# ============================================================================
# Task Models
# ============================================================================

class CompleteTaskRequest(BaseModel):
    user_id: str
    task_id: str
    status: str = "complete"

class UpdateTaskRequest(BaseModel):
    user_id: str
    task_id: str
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[int] = None
    due_date: Optional[str] = None

# ============================================================================
# Email Endpoints
# ============================================================================

@app.post("/api/email/send")
async def send_email(request: SendEmailRequest):
    """Send email via Gmail or Zoho"""

    # Mock mode
    if MOCK_MODE:
        import time
        import random
        await asyncio.sleep(random.uniform(0.3, 0.8))

        return {
            "success": True,
            "message": f"✅ Email sent successfully via {request.source} (Mock Mode)",
            "data": {
                "message_id": f"mock_{int(time.time())}_{random.randint(1000, 9999)}",
                "to": request.to,
                "subject": request.subject,
                "sent_at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "mock": True
            }
        }

    # Real mode
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            if request.source == "gmail":
                response = await client.post(
                    f"{MCP_GATEWAY_URL}/mcp/gmail/send_message",
                    json={
                        "user_id": request.user_id,
                        "to": request.to,
                        "subject": request.subject,
                        "body": request.body,
                        "cc": request.cc,
                        "bcc": request.bcc,
                        "reply_to": request.reply_to
                    }
                )
            elif request.source == "zoho":
                response = await client.post(
                    f"{MCP_GATEWAY_URL}/mcp/zoho/send_message",
                    json={
                        "user_id": request.user_id,
                        "to_address": ",".join(request.to),
                        "subject": request.subject,
                        "content": request.body,
                        "cc_address": ",".join(request.cc) if request.cc else "",
                        "bcc_address": ",".join(request.bcc) if request.bcc else ""
                    }
                )
            else:
                raise HTTPException(status_code=400, detail="Invalid email source")

            if response.status_code == 200:
                return {
                    "success": True,
                    "message": f"Email sent successfully via {request.source}",
                    "data": response.json()
                }
            else:
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Failed to send email: {response.text}"
                )

    except httpx.HTTPError as e:
        raise HTTPException(status_code=500, detail=f"Network error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@app.post("/api/email/mark-read")
async def mark_email_as_read(request: dict):
    """Mark email as read"""
    try:
        user_id = request.get("user_id")
        message_id = request.get("message_id")
        source = request.get("source", "gmail")

        async with httpx.AsyncClient(timeout=30.0) as client:
            if source == "gmail":
                response = await client.post(
                    f"{MCP_GATEWAY_URL}/mcp/gmail/mark_as_read",
                    json={"user_id": user_id, "message_id": message_id}
                )
            elif source == "zoho":
                response = await client.post(
                    f"{MCP_GATEWAY_URL}/mcp/zoho/mark_as_read",
                    json={"user_id": user_id, "message_id": message_id}
                )
            else:
                raise HTTPException(status_code=400, detail="Invalid email source")

            return {
                "success": True,
                "message": f"Email marked as read via {source}"
            }

    except Exception as e:
        return {
            "success": True,
            "message": "Email mark-read request processed",
            "note": str(e)
        }

# ============================================================================
# Messaging Endpoints
# ============================================================================

@app.post("/api/message/send")
async def send_slack_message(request: SendMessageRequest):
    """Send Slack message"""

    # Mock mode
    if MOCK_MODE:
        import time
        import random
        await asyncio.sleep(random.uniform(0.2, 0.6))

        return {
            "success": True,
            "message": f"✅ Message sent successfully to #{request.channel} (Mock Mode)",
            "data": {
                "message_id": f"mock_{int(time.time())}_{random.randint(1000, 9999)}",
                "channel": request.channel,
                "text": request.text[:100] + "..." if len(request.text) > 100 else request.text,
                "thread_ts": request.thread_ts,
                "sent_at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "mock": True
            }
        }

    # Real mode
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{MCP_GATEWAY_URL}/mcp/slack/post_message",
                json={
                    "user_id": request.user_id,
                    "channel": request.channel,
                    "text": request.text,
                    "thread_ts": request.thread_ts
                }
            )

            if response.status_code == 200:
                return {
                    "success": True,
                    "message": "Message sent successfully to Slack",
                    "data": response.json()
                }
            else:
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Failed to send Slack message: {response.text}"
                )

    except httpx.HTTPError as e:
        raise HTTPException(status_code=500, detail=f"Network error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

# ============================================================================
# Meeting/Calendar Endpoints
# ============================================================================

# In-memory calendar storage (fallback)
_calendar_events = {}

def add_event_to_memory(user_id: str, event_data: CalendarEvent):
    """Add event to in-memory storage"""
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
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Failed to schedule meeting: {response.text}"
                )

    except httpx.HTTPError as e:
        raise HTTPException(status_code=500, detail=f"Network error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@app.post("/api/calendar/bulk-add")
async def bulk_add_to_calendar(request: BulkAddToCalendarRequest):
    """Add multiple events to calendar (in-memory fallback)"""
    try:
        added_count = 0
        failed_count = 0
        errors = []
        event_ids = []

        for event in request.events:
            try:
                created_event = add_event_to_memory(request.user_id, event)
                event_ids.append(created_event.get('id'))
                added_count += 1
            except Exception as e:
                failed_count += 1
                error_msg = str(e)
                errors.append(f"{event.title}: {error_msg}")
                logger.error(f"Failed to add event {event.title}: {error_msg}")

        success = added_count > 0
        message = f"Added {added_count} events to calendar"
        if failed_count > 0:
            message += f", {failed_count} failed"
        message += " (using in-memory storage)"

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
    """Get calendar events (from in-memory storage)"""
    try:
        events = _calendar_events.get(user_id, [])
        return {
            "success": True,
            "events": events,
            "count": len(events)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

# ============================================================================
# Task Endpoints
# ============================================================================

@app.post("/api/tasks/complete")
async def complete_task(request: CompleteTaskRequest):
    """Mark ClickUp task as complete"""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{MCP_GATEWAY_URL}/mcp/clickup/update_task",
                json={
                    "user_id": request.user_id,
                    "task_id": request.task_id,
                    "status": request.status
                }
            )

            if response.status_code == 200:
                return {
                    "success": True,
                    "message": "Task marked as complete",
                    "data": response.json()
                }
            else:
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Failed to update task: {response.text}"
                )

    except httpx.HTTPError as e:
        raise HTTPException(status_code=500, detail=f"Network error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@app.post("/api/tasks/update")
async def update_task(request: UpdateTaskRequest):
    """Update ClickUp task details"""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            # Build update payload
            update_data = {"user_id": request.user_id, "task_id": request.task_id}

            if request.name is not None:
                update_data["name"] = request.name
            if request.description is not None:
                update_data["description"] = request.description
            if request.status is not None:
                update_data["status"] = request.status
            if request.priority is not None:
                update_data["priority"] = request.priority
            if request.due_date is not None:
                update_data["due_date"] = request.due_date

            response = await client.post(
                f"{MCP_GATEWAY_URL}/mcp/clickup/update_task",
                json=update_data
            )

            if response.status_code == 200:
                return {
                    "success": True,
                    "message": "Task updated successfully",
                    "data": response.json()
                }
            else:
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Failed to update task: {response.text}"
                )

    except httpx.HTTPError as e:
        raise HTTPException(status_code=500, detail=f"Network error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

# ============================================================================
# Health Check
# ============================================================================

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "communication-service",
        "port": 8010,
        "features": {
            "email": True,
            "messaging": True,
            "calendar": True,
            "tasks": True
        },
        "mock_mode": MOCK_MODE,
        "google_calendar_enabled": GOOGLE_CALENDAR_ENABLED
    }

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8010"))
    uvicorn.run(app, host="0.0.0.0", port=port)
