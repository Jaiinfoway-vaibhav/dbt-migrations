"""
Activity Hub Service
Comprehensive service for fetching, managing, and acting on all user activities
from Gmail, Zoho, Slack, ClickUp, Zoom, and Google Drive
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import httpx
import os
from datetime import datetime, timedelta

app = FastAPI(title="Activity Hub Service")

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

class FetchActivitiesRequest(BaseModel):
    user_id: str
    hours: int = 168  # Default 7 days

class SendEmailRequest(BaseModel):
    user_id: str
    to: List[str]
    subject: str
    body: str
    cc: Optional[List[str]] = []
    reply_to: Optional[str] = None
    source: str = "gmail"  # gmail or zoho

class SendMessageRequest(BaseModel):
    user_id: str
    channel: str
    text: str
    thread_ts: Optional[str] = None

class CompleteTaskRequest(BaseModel):
    user_id: str
    task_id: str
    status: str = "complete"

class ScheduleMeetingRequest(BaseModel):
    user_id: str
    title: str
    start_time: str
    duration_minutes: int
    attendees: List[str]
    description: Optional[str] = ""

class ChatQueryRequest(BaseModel):
    user_id: str
    query: str
    context: Optional[List[Dict]] = []

class ActionButtonRequest(BaseModel):
    user_id: str
    action: str  # "plan_day", "summarize_emails", "prioritize_tasks", etc.
    filters: Optional[Dict] = {}

# ============================================================================
# MCP Integration Functions
# ============================================================================

async def fetch_gmail_emails(user_id: str, hours: int) -> List[Dict]:
    """Fetch real emails from Gmail via MCP"""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{MCP_GATEWAY_URL}/mcp/gmail/list_messages",
                json={
                    "user_id": user_id,
                    "max_results": 50,
                    "query": f"after:{int((datetime.now() - timedelta(hours=hours)).timestamp())}"
                }
            )

            if response.status_code == 200:
                data = response.json()
                emails = []

                for msg in data.get("messages", []):
                    # Get full message details
                    detail_response = await client.post(
                        f"{MCP_GATEWAY_URL}/mcp/gmail/get_message",
                        json={"user_id": user_id, "message_id": msg["id"]}
                    )

                    if detail_response.status_code == 200:
                        email_data = detail_response.json()
                        emails.append({
                            "id": msg["id"],
                            "activity_type": "email",
                            "source": "gmail",
                            "timestamp": email_data.get("internalDate"),
                            "data": {
                                "from": email_data.get("from"),
                                "to": email_data.get("to"),
                                "subject": email_data.get("subject"),
                                "snippet": email_data.get("snippet"),
                                "body": email_data.get("body"),
                                "labels": email_data.get("labelIds", []),
                                "attachments": email_data.get("attachments", []),
                                "thread_id": email_data.get("threadId")
                            },
                            "priority": "urgent" if "IMPORTANT" in email_data.get("labelIds", []) else "normal"
                        })

                return emails

            return []
    except Exception as e:
        print(f"Error fetching Gmail emails: {e}")
        return []

async def fetch_zoho_emails(user_id: str, hours: int) -> List[Dict]:
    """Fetch real emails from Zoho via MCP"""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{MCP_GATEWAY_URL}/mcp/zoho/list_messages",
                json={"user_id": user_id, "folder": "INBOX", "limit": 50}
            )

            if response.status_code == 200:
                data = response.json()
                return [{
                    "id": msg["messageId"],
                    "activity_type": "email",
                    "source": "zoho",
                    "timestamp": msg.get("receivedTime"),
                    "data": {
                        "from": msg.get("fromAddress"),
                        "to": msg.get("toAddress"),
                        "subject": msg.get("subject"),
                        "snippet": msg.get("summary"),
                        "attachments": msg.get("hasAttachment", False)
                    },
                    "priority": "high" if msg.get("flagged") else "normal"
                } for msg in data.get("data", [])]

            return []
    except Exception as e:
        print(f"Error fetching Zoho emails: {e}")
        return []

async def fetch_slack_messages(user_id: str, hours: int) -> List[Dict]:
    """Fetch real Slack messages via MCP"""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            # Get channels where user is mentioned
            response = await client.post(
                f"{MCP_GATEWAY_URL}/mcp/slack/search_messages",
                json={
                    "user_id": user_id,
                    "query": f"<@{user_id}>",
                    "count": 50
                }
            )

            if response.status_code == 200:
                data = response.json()
                return [{
                    "id": msg["ts"],
                    "activity_type": "message",
                    "source": "slack",
                    "timestamp": msg.get("ts"),
                    "data": {
                        "channel": msg.get("channel", {}).get("name"),
                        "author": msg.get("user"),
                        "text": msg.get("text"),
                        "thread_ts": msg.get("thread_ts"),
                        "reactions": msg.get("reactions", []),
                        "attachments": msg.get("files", [])
                    },
                    "priority": "high" if "<@" + user_id + ">" in msg.get("text", "") else "normal"
                } for msg in data.get("messages", [])]

            return []
    except Exception as e:
        print(f"Error fetching Slack messages: {e}")
        return []

async def fetch_clickup_tasks(user_id: str) -> List[Dict]:
    """Fetch real ClickUp tasks via MCP"""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{MCP_GATEWAY_URL}/mcp/clickup/get_tasks",
                json={"user_id": user_id, "assignee": user_id}
            )

            if response.status_code == 200:
                data = response.json()
                return [{
                    "id": task["id"],
                    "activity_type": "task",
                    "source": "clickup",
                    "timestamp": task.get("date_created"),
                    "data": {
                        "name": task.get("name"),
                        "description": task.get("description"),
                        "status": task.get("status", {}).get("status"),
                        "priority": task.get("priority"),
                        "due_date": task.get("due_date"),
                        "assignees": task.get("assignees", []),
                        "tags": task.get("tags", []),
                        "project": task.get("project", {}).get("name"),
                        "estimate": task.get("time_estimate")
                    },
                    "priority": "urgent" if task.get("priority", {}).get("priority") == "urgent" else "normal"
                } for task in data.get("tasks", [])]

            return []
    except Exception as e:
        print(f"Error fetching ClickUp tasks: {e}")
        return []

async def fetch_zoom_meetings(user_id: str) -> List[Dict]:
    """Fetch real Zoom meetings via MCP"""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{MCP_GATEWAY_URL}/mcp/zoom/list_meetings",
                json={"user_id": user_id, "type": "upcoming"}
            )

            if response.status_code == 200:
                data = response.json()
                return [{
                    "id": meeting["id"],
                    "activity_type": "meeting",
                    "source": "zoom",
                    "timestamp": meeting.get("start_time"),
                    "data": {
                        "title": meeting.get("topic"),
                        "start_time": meeting.get("start_time"),
                        "duration": meeting.get("duration"),
                        "join_url": meeting.get("join_url"),
                        "host": meeting.get("host_email"),
                        "attendees": meeting.get("participants", [])
                    },
                    "priority": "high" if meeting.get("type") == 2 else "normal"
                } for meeting in data.get("meetings", [])]

            return []
    except Exception as e:
        print(f"Error fetching Zoom meetings: {e}")
        return []

# ============================================================================
# API Endpoints
# ============================================================================

@app.post("/api/activities/fetch")
async def fetch_all_activities(request: FetchActivitiesRequest):
    """Fetch ALL activities from all sources"""

    # Fetch from all sources in parallel
    gmail_emails, zoho_emails, slack_messages, clickup_tasks, zoom_meetings = await asyncio.gather(
        fetch_gmail_emails(request.user_id, request.hours),
        fetch_zoho_emails(request.user_id, request.hours),
        fetch_slack_messages(request.user_id, request.hours),
        fetch_clickup_tasks(request.user_id),
        fetch_zoom_meetings(request.user_id)
    )

    # Combine all activities
    all_activities = (
        gmail_emails +
        zoho_emails +
        slack_messages +
        clickup_tasks +
        zoom_meetings
    )

    # Sort by priority and timestamp
    all_activities.sort(key=lambda x: (
        {"urgent": 0, "high": 1, "normal": 2, "low": 3}.get(x["priority"], 2),
        -int(x.get("timestamp", 0))
    ))

    return {
        "total": len(all_activities),
        "activities": all_activities,
        "breakdown": {
            "emails": len(gmail_emails) + len(zoho_emails),
            "messages": len(slack_messages),
            "tasks": len(clickup_tasks),
            "meetings": len(zoom_meetings)
        }
    }

@app.post("/api/email/send")
async def send_email(request: SendEmailRequest):
    """Send email via Gmail or Zoho"""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            mcp_endpoint = f"{MCP_GATEWAY_URL}/mcp/{request.source}/send_message"

            response = await client.post(
                mcp_endpoint,
                json={
                    "user_id": request.user_id,
                    "to": request.to,
                    "subject": request.subject,
                    "body": request.body,
                    "cc": request.cc,
                    "reply_to": request.reply_to
                }
            )

            if response.status_code == 200:
                return {"success": True, "message": "Email sent successfully"}
            else:
                raise HTTPException(status_code=response.status_code, detail="Failed to send email")

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/message/send")
async def send_slack_message(request: SendMessageRequest):
    """Send Slack message"""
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
                return {"success": True, "message": "Message sent successfully"}
            else:
                raise HTTPException(status_code=response.status_code, detail="Failed to send message")

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/task/complete")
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
                return {"success": True, "message": "Task updated successfully"}
            else:
                raise HTTPException(status_code=response.status_code, detail="Failed to update task")

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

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
                    "settings": {
                        "host_video": True,
                        "participant_video": True,
                        "join_before_host": False
                    }
                }
            )

            if response.status_code == 200:
                meeting_data = response.json()
                # Send calendar invites to attendees
                # TODO: Integrate with Google Calendar API

                return {
                    "success": True,
                    "meeting": meeting_data,
                    "message": "Meeting scheduled successfully"
                }
            else:
                raise HTTPException(status_code=response.status_code, detail="Failed to schedule meeting")

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    import asyncio

    uvicorn.run(app, host="0.0.0.0", port=8021)
