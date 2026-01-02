"""Daily briefing data models."""

from datetime import date, datetime
from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class BriefingSummary(BaseModel):
    """Summary counts and metrics."""

    counts: Dict = Field(
        default_factory=lambda: {
            "total_emails": 0,
            "unread_emails": 0,
            "urgent_emails": 0,
            "total_messages": 0,
            "mentions": 0,
            "tasks": 0,
            "high_priority_tasks": 0,
            "completed_tasks": 0,
            "meetings": 0,
            "documents": 0,
            "commits": 0,
            "pull_requests": 0,
        }
    )
    sentiment: Dict = Field(default_factory=lambda: {"positive": 0, "neutral": 0, "negative": 0})
    top_topics: List[str] = Field(default_factory=list)
    key_people: List[str] = Field(default_factory=list)


class DailyBriefing(BaseModel):
    """Daily briefing model."""

    id: Optional[str] = None
    user_id: str
    briefing_date: date
    time_range_start: datetime
    time_range_end: datetime
    summary: BriefingSummary = Field(default_factory=BriefingSummary)
    data_snapshot: Dict = Field(
        default_factory=lambda: {
            "emails": [],
            "messages": [],
            "tasks": [],
            "meetings": [],
            "documents": [],
            "github_activity": [],
        }
    )
    insights: Dict = Field(
        default_factory=lambda: {
            "priorities": [],
            "risks": [],
            "opportunities": [],
            "recommendations": [],
        }
    )
    status: str = "processing"
    processing_time_ms: Optional[int] = None
    error_message: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class DailyBriefingCreate(BaseModel):
    """Daily briefing creation model."""

    user_id: str
    briefing_date: date
    time_range_start: datetime
    time_range_end: datetime
    summary: BriefingSummary = Field(default_factory=BriefingSummary)
    data_snapshot: Dict = Field(default_factory=dict)
    insights: Dict = Field(default_factory=dict)
