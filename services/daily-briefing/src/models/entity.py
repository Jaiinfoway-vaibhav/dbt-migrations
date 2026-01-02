"""Entity data models."""

from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional
from pydantic import BaseModel


class EntityType(str, Enum):
    """Entity type enumeration."""

    PERSON = "person"
    PROJECT = "project"
    DOCUMENT = "document"
    TOPIC = "topic"
    TOOL = "tool"
    TASK = "task"
    MEETING = "meeting"


class Entity(BaseModel):
    """Entity model."""

    id: Optional[str] = None
    entity_id: str
    entity_type: EntityType
    name: str
    display_name: Optional[str] = None
    aliases: List[str] = []
    attributes: Dict = {}
    stats: Dict = {
        "mention_count": 0,
        "activity_count": 0,
        "last_activity": None,
        "sentiment_score": 0,
    }
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class EntityCreate(BaseModel):
    """Entity creation model."""

    entity_id: str
    entity_type: EntityType
    name: str
    display_name: Optional[str] = None
    aliases: List[str] = []
    attributes: Dict = {}
