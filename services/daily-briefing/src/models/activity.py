"""Activity data models."""

from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class ActivityType(str, Enum):
    """Activity type enumeration."""

    EMAIL = "email"
    MESSAGE = "message"
    TASK = "task"
    MEETING = "meeting"
    COMMIT = "commit"
    PULL_REQUEST = "pr"
    ISSUE = "issue"
    DOCUMENT = "document"


class ActivityCategory(str, Enum):
    """Activity category enumeration."""

    COMMUNICATION = "communication"
    WORK = "work"
    COLLABORATION = "collaboration"
    CODE = "code"


class ActivityEntities(BaseModel):
    """Entities extracted from activity."""

    people: List[str] = Field(default_factory=list)
    projects: List[str] = Field(default_factory=list)
    documents: List[str] = Field(default_factory=list)
    topics: List[str] = Field(default_factory=list)
    mentions: List[str] = Field(default_factory=list)


class Activity(BaseModel):
    """Activity model."""

    id: Optional[str] = None
    user_id: str
    activity_id: str
    source: str  # gmail, slack, clickup, etc.
    activity_type: ActivityType
    category: Optional[ActivityCategory] = None
    data: Dict = Field(default_factory=dict)
    entities: ActivityEntities = Field(default_factory=ActivityEntities)
    timestamp: datetime
    priority: str = "normal"  # urgent, high, normal, low
    sentiment: str = "neutral"  # positive, neutral, negative
    is_read: bool = False
    is_archived: bool = False
    is_starred: bool = False
    searchable_content: str = ""
    created_at: Optional[datetime] = None
    indexed_at: Optional[datetime] = None


class ActivityCreate(BaseModel):
    """Activity creation model."""

    user_id: str
    activity_id: str
    source: str
    activity_type: ActivityType
    category: Optional[ActivityCategory] = None
    data: Dict = Field(default_factory=dict)
    entities: ActivityEntities = Field(default_factory=ActivityEntities)
    timestamp: datetime
    priority: str = "normal"
    sentiment: str = "neutral"
    searchable_content: str = ""
