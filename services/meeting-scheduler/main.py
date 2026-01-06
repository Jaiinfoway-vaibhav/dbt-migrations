"""
Meeting Scheduler Service
Schedules Zoom meetings via MCP Gateway
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import httpx
import os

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
MCP_GATEWAY_URL = os.getenv("MCP_GATEWAY_URL", "http://localhost:8003")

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

                # TODO: Send calendar invites to attendees via Google Calendar API
                # For now, we return the meeting link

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
async def bulk_add_to_calendar(request: dict):
    """Add multiple events to calendar (placeholder for Google Calendar integration)"""
    try:
        # TODO: Implement Google Calendar API integration
        # For now, we return success for frontend testing

        return {
            "success": True,
            "message": f"Added {len(request.get('events', []))} events to calendar",
            "note": "Calendar integration pending - Google Calendar API setup required"
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "meeting-scheduler", "port": 8013}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8013)
