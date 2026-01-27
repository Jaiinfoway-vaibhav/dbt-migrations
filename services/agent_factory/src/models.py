"""Pydantic models for agent factory API requests and responses."""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import uuid4

from pydantic import BaseModel, Field


class TrustLevel(str, Enum):
    UNTRUSTED = "untrusted"
    BASIC = "basic"
    VERIFIED = "verified"
    TRUSTED = "trusted"
    PRIVILEGED = "privileged"


class AgentCapability(str, Enum):
    READ = "read"
    WRITE = "write"
    EXECUTE = "execute"
    COMMUNICATE = "communicate"
    ANALYZE = "analyze"
    GENERATE = "generate"


class AgentCreationState(str, Enum):
    """States in the agent creation workflow."""
    INITIAL_REQUEST = "initial_request"
    PLAN_GENERATED = "plan_generated"
    PLAN_MODIFICATION = "plan_modification"
    PLAN_APPROVED = "plan_approved"
    CREDENTIALS_COLLECTED = "credentials_collected"
    CREATION_IN_PROGRESS = "creation_in_progress"
    ACTIVE = "active"
    FAILED = "failed"


# ============================================
# Workflow Models
# ============================================

class CreateWorkflowRequest(BaseModel):
    """Request to start agent creation workflow."""
    prompt: str = Field(..., description="Natural language description of desired agent")
    session_id: Optional[str] = Field(
        default=None,
        description="Session ID to fetch conversation history from database"
    )


class ToolInfo(BaseModel):
    """Information about a tool."""
    name: str
    description: str
    type: str  # mcp, custom, filesystem
    server: Optional[str] = None  # For MCP tools
    justification: Optional[str] = None


class SubAgentInfo(BaseModel):
    """Information about a sub-agent."""
    name: str
    description: str
    system_prompt: str
    tools: List[str]
    justification: Optional[str] = None


class AgentPlan(BaseModel):
    """Proposed agent plan."""
    name: str
    description: str
    system_prompt: Optional[str] = None
    tools: List[ToolInfo]
    sub_agents: List[SubAgentInfo] = []
    capabilities: List[AgentCapability]
    trust_level: TrustLevel
    estimated_credentials: List[Dict[str, Any]] = []
    # HIL (Human-in-the-Loop) configuration
    enable_hil: Optional[bool] = False
    critical_tools: Optional[List[str]] = []
    hil_timeout_seconds: Optional[int] = 300
    hil_approval_mode: Optional[str] = "smart"  # "smart" or "always"
    hil_custom_rules: Optional[List[Dict[str, Any]]] = []
    hil_smart_approval_enabled: Optional[bool] = False
    hil_smart_approval_confidence_threshold: Optional[float] = 0.8


class ExistingAgentInfo(BaseModel):
    """Information about an existing similar agent."""
    agent_id: str
    name: str
    created_by: str
    created_at: datetime
    tools_match: bool
    sub_agents_match: bool
    match_score: int
    can_reuse: bool
    needs_user_credentials: bool
    message: Optional[str] = None


class WorkflowResponse(BaseModel):
    """Response from workflow operations."""
    workflow_id: str
    state: AgentCreationState
    plan: Optional[AgentPlan] = None
    existing_agent: Optional[ExistingAgentInfo] = None
    message: Optional[str] = None


class PlanModificationRequest(BaseModel):
    """Request to modify a plan."""
    remove_tools: List[str] = []
    add_tools: List[ToolInfo] = []
    modify_sub_agents: List[Dict[str, Any]] = []
    change_description: Optional[str] = None
    change_name: Optional[str] = None


class Comment(BaseModel):
    """Comment on a specific plan element."""
    targetId: str = Field(..., description="ID of the element being commented on (e.g., 'tool:create_task', 'subagent:task_searcher', 'description', 'name')")
    text: str = Field(..., description="Comment text")
    timestamp: Optional[datetime] = None


class ProcessCommentsRequest(BaseModel):
    """Request to process comments and regenerate plan."""
    comments: List[Comment] = Field(..., description="List of comments on plan elements")


class CredentialRequirement(BaseModel):
    """Information about a credential requirement."""
    type: str  # api_key, smtp, oauth, etc.
    name: str
    label: str
    description: str
    required: bool = True
    input_type: str = "text"  # text, password, email, url
    validation_regex: Optional[str] = None


class CredentialsRequest(BaseModel):
    """User-provided credentials."""
    api_key: Dict[str, str] = {}
    smtp: Dict[str, str] = {}
    oauth: Dict[str, str] = {}
    custom: Dict[str, Any] = {}


class CredentialsResponse(BaseModel):
    """Response after credentials collection."""
    workflow_id: str
    state: AgentCreationState
    missing_requirements: List[str] = []
    ready_to_create: bool = False


class CreateAgentFromWorkflowRequest(BaseModel):
    """Request to create agent from workflow."""
    enable_citations: Optional[bool] = Field(default=False, description="Enable source citations in agent responses")
    has_knowledge_base: Optional[bool] = Field(default=False, description="Whether agent has knowledge base configured")


# ============================================
# Agent Models
# ============================================

class AgentInfo(BaseModel):
    """Basic agent information."""
    agent_id: str
    name: str
    description: str
    status: str
    created_at: datetime
    created_by: str
    is_owner: bool = False
    is_reused: bool = False
    tools_count: int = 0
    sub_agents_count: int = 0
    execution_count: int = 0
    system_prompt: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class CreateAgentResponse(BaseModel):
    """Response after agent creation."""
    agent_id: str
    workflow_id: str
    state: AgentCreationState
    status: str  # created, reused
    reused_existing: bool = False
    original_agent_id: Optional[str] = None
    agent: AgentInfo
    message: str


class ExecuteAgentRequest(BaseModel):
    """Request to execute an agent task."""
    task: str
    context: Dict[str, Any] = {}
    session_id: Optional[str] = None
    use_stale_data: Optional[bool] = Field(default=False, description="Use stored data from knowledge base instead of real-time MCP calls")


class AgentExecutionResult(BaseModel):
    """Result of agent execution."""
    agent_id: str
    task: str
    success: bool
    result: Optional[Any] = None
    error: Optional[str] = None
    tools_used: List[str] = []
    execution_time_ms: float
    trace_id: str

