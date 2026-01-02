"""
Context Aggregator Service

Pulls last 24 hours of context from all connected MCP services via Nango.
Provides a unified view of emails, chats, documents, tasks, and meetings.
"""

import asyncio
import logging
import os
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from uuid import uuid4

import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Context Aggregator",
    description="Aggregates context from all connected services via Nango",
    version="2.0.0",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Nango API configuration
NANGO_SECRET_KEY = os.getenv("NANGO_SECRET_KEY", "51a1dd9a-396e-4d9a-b84c-cf4146771014")
NANGO_API_URL = "https://api.nango.dev"

# RAG service URL
RAG_SERVICE_URL = os.getenv("RAG_SERVICE_URL", "http://localhost:8002")


# Models
class Email(BaseModel):
    id: str
    source: str  # gmail, zoho
    subject: str
    sender: str
    recipients: List[str] = []
    snippet: str = ""
    timestamp: datetime
    is_read: bool = False
    has_attachments: bool = False
    labels: List[str] = []


class ChatMessage(BaseModel):
    id: str
    source: str  # slack, teams
    channel: str
    sender: str
    content: str
    timestamp: datetime
    thread_id: Optional[str] = None
    reactions: List[str] = []


class Document(BaseModel):
    id: str
    source: str  # drive, local
    name: str
    type: str
    modified_by: str
    modified_at: datetime
    url: Optional[str] = None
    size_bytes: int = 0


class Task(BaseModel):
    id: str
    source: str  # clickup, github
    title: str
    status: str
    priority: Optional[str] = None
    assignee: Optional[str] = None
    due_date: Optional[datetime] = None
    project: Optional[str] = None
    sprint: Optional[str] = None
    updated_at: datetime


class Meeting(BaseModel):
    id: str
    source: str  # zoom
    title: str
    start_time: datetime
    end_time: Optional[datetime] = None
    duration_minutes: int = 0
    participants: List[str] = []
    has_recording: bool = False
    has_transcript: bool = False
    summary: Optional[str] = None


class DailyContext(BaseModel):
    user_id: str
    generated_at: datetime
    period_start: datetime
    period_end: datetime
    emails: List[Email] = []
    chats: List[ChatMessage] = []
    documents: List[Document] = []
    tasks: List[Task] = []
    meetings: List[Meeting] = []
    summary: Optional[str] = None
    errors: Dict[str, str] = {}


class ContextRequest(BaseModel):
    user_id: str
    hours: int = Field(default=24, ge=1, le=168)  # 1 hour to 1 week
    include_emails: bool = True
    include_chats: bool = True
    include_documents: bool = True
    include_tasks: bool = True
    include_meetings: bool = True


# HTTP client
http_client: Optional[httpx.AsyncClient] = None


async def get_client() -> httpx.AsyncClient:
    global http_client
    if http_client is None:
        http_client = httpx.AsyncClient(timeout=30.0)
    return http_client


async def get_nango_connections() -> List[dict]:
    """Get all Nango connections."""
    client = await get_client()
    try:
        response = await client.get(
            f"{NANGO_API_URL}/connections",
            headers={"Authorization": f"Bearer {NANGO_SECRET_KEY}"}
        )
        if response.status_code == 200:
            return response.json().get("connections", [])
        return []
    except Exception as e:
        logger.error(f"Error getting Nango connections: {e}")
        return []


async def call_nango_proxy(provider: str, endpoint: str, connection_id: str = None) -> Optional[Any]:
    """Call Nango proxy API for a specific provider."""
    client = await get_client()

    # If no connection_id provided, find one
    if not connection_id:
        connections = await get_nango_connections()
        for conn in connections:
            if conn.get("provider_config_key") == provider:
                connection_id = conn.get("connection_id")
                break

    if not connection_id:
        logger.warning(f"No connection found for provider: {provider}")
        return None

    try:
        response = await client.get(
            f"{NANGO_API_URL}/proxy{endpoint}",
            headers={
                "Authorization": f"Bearer {NANGO_SECRET_KEY}",
                "Connection-Id": connection_id,
                "Provider-Config-Key": provider,
            }
        )
        if response.status_code == 200:
            return response.json()
        else:
            logger.warning(f"Nango proxy returned {response.status_code} for {provider}{endpoint}: {response.text[:200]}")
            return None
    except Exception as e:
        logger.error(f"Error calling Nango proxy {provider}{endpoint}: {e}")
        return None


async def get_emails(user_id: str, since: datetime) -> tuple[List[Email], Optional[str]]:
    """Fetch emails from Gmail and Zoho Mail via Nango."""
    emails = []
    errors = []

    # Gmail - via Nango proxy
    try:
        gmail_data = await call_nango_proxy("google-mail", "/gmail/v1/users/me/messages?maxResults=30")
        if gmail_data and "messages" in gmail_data:
            # Get message details for each
            for msg_ref in gmail_data["messages"][:20]:  # Limit to 20
                msg_id = msg_ref.get("id")
                msg_detail = await call_nango_proxy("google-mail", f"/gmail/v1/users/me/messages/{msg_id}?format=metadata&metadataHeaders=From&metadataHeaders=Subject&metadataHeaders=Date")
                if msg_detail:
                    # Parse headers
                    headers = {h["name"]: h["value"] for h in msg_detail.get("payload", {}).get("headers", [])}
                    date_str = headers.get("Date", "")
                    try:
                        from email.utils import parsedate_to_datetime
                        timestamp = parsedate_to_datetime(date_str) if date_str else datetime.utcnow()
                    except:
                        timestamp = datetime.utcnow()

                    # Make timestamp timezone-naive for comparison
                    if timestamp.tzinfo is not None:
                        timestamp = timestamp.replace(tzinfo=None)

                    # Check if within time range
                    if timestamp < since:
                        continue

                    labels = msg_detail.get("labelIds", [])
                    is_read = "UNREAD" not in labels

                    emails.append(Email(
                        id=msg_id,
                        source="gmail",
                        subject=headers.get("Subject", "No Subject"),
                        sender=headers.get("From", "Unknown"),
                        recipients=[],
                        snippet=msg_detail.get("snippet", ""),
                        timestamp=timestamp,
                        is_read=is_read,
                        has_attachments=False,
                        labels=[l for l in labels if not l.startswith("CATEGORY_")],
                    ))
            logger.info(f"Gmail: Found {len([e for e in emails if e.source == 'gmail'])} emails")
    except Exception as e:
        logger.error(f"Gmail error: {e}")
        errors.append(f"Gmail: {str(e)}")

    # Zoho Mail - via Nango proxy
    try:
        # First get account ID
        accounts_data = await call_nango_proxy("zoho-mail", "/api/accounts")
        if accounts_data and "data" in accounts_data:
            account_id = accounts_data["data"][0].get("accountId") if accounts_data["data"] else None
            if account_id:
                # Get inbox folder ID
                folders_data = await call_nango_proxy("zoho-mail", f"/api/accounts/{account_id}/folders")
                inbox_folder_id = None
                if folders_data and "data" in folders_data:
                    for folder in folders_data["data"]:
                        if folder.get("folderName", "").lower() == "inbox":
                            inbox_folder_id = folder.get("folderId")
                            break

                # Get messages from the account (using messages/view endpoint)
                messages_data = await call_nango_proxy("zoho-mail", f"/api/accounts/{account_id}/messages/view")
                if messages_data and "data" in messages_data:
                    for msg in messages_data["data"][:20]:
                        date_str = msg.get("receivedTime", "")
                        try:
                            # Zoho returns timestamp in milliseconds
                            timestamp = datetime.fromtimestamp(int(date_str) / 1000) if date_str else datetime.utcnow()
                        except:
                            timestamp = datetime.utcnow()

                        # Check if within time range
                        if timestamp < since:
                            continue

                        emails.append(Email(
                            id=msg.get("messageId", str(uuid4())),
                            source="zoho",
                            subject=msg.get("subject", "No Subject"),
                            sender=msg.get("fromAddress", "Unknown"),
                            recipients=[],
                            snippet=msg.get("summary", ""),
                            timestamp=timestamp,
                            is_read=msg.get("isRead", "0") == "1",
                            has_attachments=msg.get("hasAttachment", "0") == "1",
                            labels=[],
                        ))
                    logger.info(f"Zoho: Found {len([e for e in emails if e.source == 'zoho'])} emails")
    except Exception as e:
        logger.error(f"Zoho Mail error: {e}")
        errors.append(f"Zoho: {str(e)}")

    # Sort by timestamp
    emails.sort(key=lambda x: x.timestamp, reverse=True)
    error = "; ".join(errors) if errors else None
    return emails, error


async def get_chats(user_id: str, since: datetime) -> tuple[List[ChatMessage], Optional[str]]:
    """Fetch chat messages from Slack via Nango."""
    chats = []
    errors = []

    # Slack - via Nango proxy
    try:
        # Get channels list (no /api prefix - Nango handles the base URL)
        channels_data = await call_nango_proxy("slack", "/conversations.list?types=public_channel,private_channel&limit=20")
        if channels_data and channels_data.get("ok") and "channels" in channels_data:
            member_channels = [c for c in channels_data["channels"] if c.get("is_member")]

            for channel in member_channels[:5]:  # Limit to 5 channels
                channel_id = channel.get("id")
                channel_name = channel.get("name", "unknown")

                # Get messages from this channel
                oldest_ts = str(since.timestamp())
                messages_data = await call_nango_proxy("slack", f"/conversations.history?channel={channel_id}&limit=30&oldest={oldest_ts}")

                if messages_data and messages_data.get("ok") and "messages" in messages_data:
                    for msg in messages_data["messages"]:
                        # Parse timestamp
                        ts = msg.get("ts", "0")
                        try:
                            timestamp = datetime.fromtimestamp(float(ts))
                        except:
                            timestamp = datetime.utcnow()

                        # Skip bot messages
                        if msg.get("subtype") == "bot_message":
                            continue

                        chats.append(ChatMessage(
                            id=ts,
                            source="slack",
                            channel=channel_name,
                            sender=msg.get("user", "Unknown"),
                            content=msg.get("text", ""),
                            timestamp=timestamp,
                            thread_id=msg.get("thread_ts"),
                            reactions=[r.get("name", "") for r in msg.get("reactions", [])],
                        ))

            logger.info(f"Slack: Found {len(chats)} messages from {len(member_channels)} channels")
    except Exception as e:
        logger.error(f"Slack error: {e}")
        errors.append(f"Slack: {str(e)}")

    chats.sort(key=lambda x: x.timestamp, reverse=True)
    error = "; ".join(errors) if errors else None
    return chats, error


async def get_documents(user_id: str, since: datetime) -> tuple[List[Document], Optional[str]]:
    """Fetch documents from RAG service (local uploaded files)."""
    documents = []
    errors = []

    # Get documents from RAG service by searching and extracting unique docs
    try:
        client = await get_client()

        # Use search to get document metadata (since /documents may be empty without DB persistence)
        response = await client.post(
            f"{RAG_SERVICE_URL}/api/rag/search",
            json={"query": "document", "top_k": 100}
        )

        if response.status_code == 200:
            search_data = response.json()

            # Extract unique documents from search results
            seen_doc_ids = set()
            for result in search_data.get("results", []):
                metadata = result.get("metadata", {})
                doc_id = metadata.get("document_id", "")

                if doc_id and doc_id not in seen_doc_ids:
                    seen_doc_ids.add(doc_id)

                    # Use current time as modified_at (RAG doesn't track upload time in chunks)
                    modified_at = datetime.utcnow()

                    documents.append(Document(
                        id=doc_id,
                        source="local",
                        name=metadata.get("filename", "Unknown"),
                        type=metadata.get("file_type", "unknown"),
                        modified_by="User",
                        modified_at=modified_at,
                        url=None,
                        size_bytes=metadata.get("total_chars", 0),
                    ))

            logger.info(f"RAG: Found {len(documents)} documents from search")
    except Exception as e:
        logger.error(f"RAG documents error: {e}")
        errors.append(f"Documents: {str(e)}")

    documents.sort(key=lambda x: x.modified_at, reverse=True)
    error = "; ".join(errors) if errors else None
    return documents, error


async def get_tasks(user_id: str, since: datetime) -> tuple[List[Task], Optional[str]]:
    """Fetch tasks from ClickUp and GitHub via Nango."""
    tasks = []
    errors = []

    # ClickUp - via Nango proxy
    try:
        # Get teams/workspaces
        teams_data = await call_nango_proxy("clickup", "/api/v2/team")
        if teams_data and "teams" in teams_data:
            for team in teams_data["teams"][:2]:  # Limit to 2 teams
                team_id = team.get("id")
                team_name = team.get("name", "Unknown")

                # Get spaces in the team
                spaces_data = await call_nango_proxy("clickup", f"/api/v2/team/{team_id}/space?archived=false")
                if spaces_data and "spaces" in spaces_data:
                    for space in spaces_data["spaces"][:3]:  # Limit to 3 spaces
                        space_id = space.get("id")

                        # Get lists in the space
                        lists_data = await call_nango_proxy("clickup", f"/api/v2/space/{space_id}/list?archived=false")
                        if lists_data and "lists" in lists_data:
                            for lst in lists_data["lists"][:3]:  # Limit to 3 lists
                                list_id = lst.get("id")
                                list_name = lst.get("name", "Unknown")

                                # Get tasks in the list
                                tasks_data = await call_nango_proxy("clickup", f"/api/v2/list/{list_id}/task?archived=false")
                                if tasks_data and "tasks" in tasks_data:
                                    for task in tasks_data["tasks"]:
                                        # Parse updated time
                                        updated_str = task.get("date_updated", "")
                                        try:
                                            updated_at = datetime.fromtimestamp(int(updated_str) / 1000) if updated_str else datetime.utcnow()
                                        except:
                                            updated_at = datetime.utcnow()

                                        # Parse due date
                                        due_str = task.get("due_date")
                                        due_date = None
                                        if due_str:
                                            try:
                                                due_date = datetime.fromtimestamp(int(due_str) / 1000)
                                            except:
                                                pass

                                        # Get status and priority
                                        status_obj = task.get("status") or {}
                                        priority_obj = task.get("priority") or {}

                                        # Get assignee
                                        assignees = task.get("assignees", [])
                                        assignee = assignees[0].get("username") if assignees else None

                                        tasks.append(Task(
                                            id=task.get("id", str(uuid4())),
                                            source="clickup",
                                            title=task.get("name", "Untitled"),
                                            status=status_obj.get("status", "unknown") if isinstance(status_obj, dict) else "unknown",
                                            priority=priority_obj.get("priority") if isinstance(priority_obj, dict) else None,
                                            assignee=assignee,
                                            due_date=due_date,
                                            project=f"{team_name} / {list_name}",
                                            updated_at=updated_at,
                                        ))
            logger.info(f"ClickUp: Found {len([t for t in tasks if t.source == 'clickup'])} tasks")
    except Exception as e:
        logger.error(f"ClickUp error: {e}")
        errors.append(f"ClickUp: {str(e)}")

    # GitHub - via Nango proxy
    try:
        repos_data = await call_nango_proxy("github", "/user/repos?sort=updated&per_page=10")
        if repos_data:
            for repo in repos_data[:5]:  # Limit to 5 repos
                repo_name = repo.get("full_name", "")
                updated_str = repo.get("updated_at", "")

                try:
                    updated_at = datetime.fromisoformat(updated_str.replace("Z", "+00:00")) if updated_str else datetime.utcnow()
                except:
                    updated_at = datetime.utcnow()

                # Make timezone-naive
                if updated_at.tzinfo is not None:
                    updated_at = updated_at.replace(tzinfo=None)

                # Check if within time range
                if updated_at < since:
                    continue

                # Add repo as a "task" for activity tracking
                tasks.append(Task(
                    id=str(repo.get("id", uuid4())),
                    source="github",
                    title=f"Activity in {repo.get('name', 'repo')}",
                    status="active",
                    priority=None,
                    assignee=None,
                    project=repo_name,
                    updated_at=updated_at,
                ))
            logger.info(f"GitHub: Found {len([t for t in tasks if t.source == 'github'])} repo activities")
    except Exception as e:
        logger.error(f"GitHub error: {e}")
        errors.append(f"GitHub: {str(e)}")

    tasks.sort(key=lambda x: x.updated_at, reverse=True)
    error = "; ".join(errors) if errors else None
    return tasks, error


async def get_meetings(user_id: str, since: datetime) -> tuple[List[Meeting], Optional[str]]:
    """Fetch meetings from Zoom via Nango."""
    meetings = []
    errors = []

    # Zoom meetings - via Nango proxy
    try:
        # Get scheduled meetings (no /v2 prefix - Nango handles the base URL)
        meetings_data = await call_nango_proxy("zoom", "/users/me/meetings?type=scheduled&page_size=30")
        if meetings_data and "meetings" in meetings_data:
            for mtg in meetings_data["meetings"]:
                # Parse start time
                start_str = mtg.get("start_time", "")
                try:
                    start_time = datetime.fromisoformat(start_str.replace("Z", "+00:00")) if start_str else datetime.utcnow()
                except:
                    start_time = datetime.utcnow()

                # Make timezone-naive
                if start_time.tzinfo is not None:
                    start_time = start_time.replace(tzinfo=None)

                meetings.append(Meeting(
                    id=str(mtg.get("id", uuid4())),
                    source="zoom",
                    title=mtg.get("topic", "Untitled Meeting"),
                    start_time=start_time,
                    duration_minutes=mtg.get("duration", 0),
                    participants=[],
                    has_recording=False,
                    has_transcript=False,
                ))
            logger.info(f"Zoom: Found {len(meetings)} scheduled meetings")

        # Get upcoming meetings
        upcoming_data = await call_nango_proxy("zoom", "/users/me/meetings?type=upcoming&page_size=30")
        if upcoming_data and "meetings" in upcoming_data:
            existing_ids = {m.id for m in meetings}
            for mtg in upcoming_data["meetings"]:
                mtg_id = str(mtg.get("id", uuid4()))
                if mtg_id in existing_ids:
                    continue

                start_str = mtg.get("start_time", "")
                try:
                    start_time = datetime.fromisoformat(start_str.replace("Z", "+00:00")) if start_str else datetime.utcnow()
                except:
                    start_time = datetime.utcnow()

                # Make timezone-naive
                if start_time.tzinfo is not None:
                    start_time = start_time.replace(tzinfo=None)

                meetings.append(Meeting(
                    id=mtg_id,
                    source="zoom",
                    title=mtg.get("topic", "Untitled Meeting"),
                    start_time=start_time,
                    duration_minutes=mtg.get("duration", 0),
                    participants=[],
                    has_recording=False,
                    has_transcript=False,
                ))
            logger.info(f"Zoom: Added upcoming meetings, total: {len(meetings)}")

    except Exception as e:
        logger.error(f"Zoom error: {e}")
        errors.append(f"Zoom: {str(e)}")

    meetings.sort(key=lambda x: x.start_time, reverse=False)  # Upcoming first
    error = "; ".join(errors) if errors else None
    return meetings, error


# API Endpoints
@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "context-aggregator",
        "version": "2.0.0",
        "timestamp": datetime.utcnow().isoformat(),
    }


@app.post("/api/context/daily", response_model=DailyContext)
async def get_daily_context(request: ContextRequest):
    """Get aggregated context for the specified time period."""
    period_end = datetime.utcnow()
    period_start = period_end - timedelta(hours=request.hours)

    errors = {}

    # Fetch all data in parallel
    async def fetch_emails():
        if request.include_emails:
            return await get_emails(request.user_id, period_start)
        return [], None

    async def fetch_chats():
        if request.include_chats:
            return await get_chats(request.user_id, period_start)
        return [], None

    async def fetch_documents():
        if request.include_documents:
            return await get_documents(request.user_id, period_start)
        return [], None

    async def fetch_tasks():
        if request.include_tasks:
            return await get_tasks(request.user_id, period_start)
        return [], None

    async def fetch_meetings():
        if request.include_meetings:
            return await get_meetings(request.user_id, period_start)
        return [], None

    results = await asyncio.gather(
        fetch_emails(),
        fetch_chats(),
        fetch_documents(),
        fetch_tasks(),
        fetch_meetings(),
        return_exceptions=True,
    )

    # Process results
    emails, chats, documents, task_list, meetings = [], [], [], [], []

    if isinstance(results[0], Exception):
        errors["emails"] = str(results[0])
    else:
        emails, email_error = results[0]
        if email_error:
            errors["emails"] = email_error

    if isinstance(results[1], Exception):
        errors["chats"] = str(results[1])
    else:
        chats, chat_error = results[1]
        if chat_error:
            errors["chats"] = chat_error

    if isinstance(results[2], Exception):
        errors["documents"] = str(results[2])
    else:
        documents, doc_error = results[2]
        if doc_error:
            errors["documents"] = doc_error

    if isinstance(results[3], Exception):
        errors["tasks"] = str(results[3])
    else:
        task_list, task_error = results[3]
        if task_error:
            errors["tasks"] = task_error

    if isinstance(results[4], Exception):
        errors["meetings"] = str(results[4])
    else:
        meetings, meeting_error = results[4]
        if meeting_error:
            errors["meetings"] = meeting_error

    logger.info(f"Context aggregated: {len(emails)} emails, {len(chats)} chats, {len(documents)} docs, {len(task_list)} tasks, {len(meetings)} meetings")

    return DailyContext(
        user_id=request.user_id,
        generated_at=datetime.utcnow(),
        period_start=period_start,
        period_end=period_end,
        emails=emails,
        chats=chats,
        documents=documents,
        tasks=task_list,
        meetings=meetings,
        errors=errors,
    )


@app.get("/api/context/summary")
async def get_context_summary(
    user_id: str,
    hours: int = Query(default=24, ge=1, le=168),
):
    """Get a quick summary of context without full details."""
    period_start = datetime.utcnow() - timedelta(hours=hours)

    # Get counts only (lightweight)
    emails, _ = await get_emails(user_id, period_start)
    chats, _ = await get_chats(user_id, period_start)
    documents, _ = await get_documents(user_id, period_start)
    tasks, _ = await get_tasks(user_id, period_start)
    meetings, _ = await get_meetings(user_id, period_start)

    # Count unread/urgent items
    unread_emails = len([e for e in emails if not e.is_read])
    high_priority_tasks = len([t for t in tasks if t.priority and t.priority.lower() in ["1", "high", "urgent"]])

    return {
        "user_id": user_id,
        "period_hours": hours,
        "counts": {
            "emails": len(emails),
            "unread_emails": unread_emails,
            "chats": len(chats),
            "documents": len(documents),
            "tasks": len(tasks),
            "high_priority_tasks": high_priority_tasks,
            "meetings": len(meetings),
        },
        "generated_at": datetime.utcnow().isoformat(),
    }


@app.get("/api/context/emails")
async def get_emails_only(
    user_id: str,
    hours: int = Query(default=24, ge=1, le=168),
):
    """Get only emails for the specified period."""
    since = datetime.utcnow() - timedelta(hours=hours)
    emails, error = await get_emails(user_id, since)
    return {"emails": [e.dict() for e in emails], "error": error}


@app.get("/api/context/chats")
async def get_chats_only(
    user_id: str,
    hours: int = Query(default=24, ge=1, le=168),
):
    """Get only chat messages for the specified period."""
    since = datetime.utcnow() - timedelta(hours=hours)
    chats, error = await get_chats(user_id, since)
    return {"chats": [c.dict() for c in chats], "error": error}


@app.get("/api/context/tasks")
async def get_tasks_only(
    user_id: str,
    hours: int = Query(default=24, ge=1, le=168),
):
    """Get only tasks for the specified period."""
    since = datetime.utcnow() - timedelta(hours=hours)
    tasks, error = await get_tasks(user_id, since)
    return {"tasks": [t.dict() for t in tasks], "error": error}


@app.get("/api/context/meetings")
async def get_meetings_only(
    user_id: str,
    hours: int = Query(default=24, ge=1, le=168),
):
    """Get only meetings for the specified period."""
    since = datetime.utcnow() - timedelta(hours=hours)
    meetings, error = await get_meetings(user_id, since)
    return {"meetings": [m.dict() for m in meetings], "error": error}


# Startup/shutdown
@app.on_event("startup")
async def startup():
    logger.info("Context Aggregator v2.0 starting up...")
    logger.info(f"Nango API URL: {NANGO_API_URL}")


@app.on_event("shutdown")
async def shutdown():
    global http_client
    if http_client:
        await http_client.aclose()
    logger.info("Context Aggregator shut down")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 8006)))
