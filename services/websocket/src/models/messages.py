"""WebSocket message models."""

from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, Literal
from datetime import datetime


class ChatMessage(BaseModel):
    """Incoming chat message from client."""

    type: Literal["message", "research"] = "message"
    content: str = Field(..., min_length=1, max_length=10000)
    session_id: str
    user_id: Optional[str] = None
    metadata: Optional[dict] = None
    research_params: Optional[dict] = None


class ChatResponse(BaseModel):
    """Outgoing chat message to client."""
    model_config = ConfigDict(ser_json_timedelta="iso8601")

    type: Literal["message", "error", "system"] = "message"
    content: str
    role: Literal["user", "assistant", "system"] = "assistant"
    session_id: str
    message_id: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    metadata: Optional[dict] = None


class SystemMessage(BaseModel):
    """System notification message."""
    model_config = ConfigDict(ser_json_timedelta="iso8601")

    type: Literal["system"] = "system"
    event: str  # e.g., "user_joined", "user_left", "error"
    content: str
    session_id: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ErrorMessage(BaseModel):
    """Error message to client."""
    model_config = ConfigDict(ser_json_timedelta="iso8601")

    type: Literal["error"] = "error"
    error: str
    code: Optional[str] = None
    session_id: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ApprovalRequestMessage(BaseModel):
    """Approval request message for Human-in-the-Loop."""
    model_config = ConfigDict(ser_json_timedelta="iso8601")

    type: Literal["approval_request"] = "approval_request"
    approval_id: str
    agent_id: str
    tool_name: str
    tool_arguments: dict
    session_id: str
    expires_at: datetime
    timeout_seconds: int
    metadata: Optional[dict] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ApprovalResponseMessage(BaseModel):
    """Approval response message from client."""
    type: Literal["approval_response"] = "approval_response"
    approval_id: str
    decision: Literal["approved", "rejected"]
    reason: Optional[str] = None
    session_id: str
