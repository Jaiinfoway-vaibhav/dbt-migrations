"""Insight data models."""

from datetime import datetime
from enum import Enum
from typing import Dict, Optional
from pydantic import BaseModel, Field


class InsightType(str, Enum):
    """Insight type enumeration."""

    PRIORITY = "priority"
    RISK = "risk"
    OPPORTUNITY = "opportunity"
    RECOMMENDATION = "recommendation"


class InsightSeverity(str, Enum):
    """Insight severity enumeration."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Insight(BaseModel):
    """Insight model."""

    id: Optional[str] = None
    user_id: str
    insight_id: str
    insight_type: InsightType
    category: Optional[str] = None
    severity: InsightSeverity = InsightSeverity.MEDIUM
    title: str
    description: str
    recommendation: Optional[str] = None
    evidence: Dict = Field(default_factory=lambda: {"activities": [], "entities": [], "metrics": {}})
    status: str = "new"  # new, viewed, acted_on, dismissed
    user_action: Dict = Field(default_factory=dict)
    generated_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class InsightCreate(BaseModel):
    """Insight creation model."""

    user_id: str
    insight_id: str
    insight_type: InsightType
    category: Optional[str] = None
    severity: InsightSeverity = InsightSeverity.MEDIUM
    title: str
    description: str
    recommendation: Optional[str] = None
    evidence: Dict = Field(default_factory=dict)
