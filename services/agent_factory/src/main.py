"""
Agent Factory Service

Creates dynamic agents on demand based on user prompts.
Agents are created with specific capabilities, tools, and behaviors.
"""

# Apply Python 3.12 compatibility patch for Pydantic v1
import sys
if sys.version_info >= (3, 12):
    try:
        import pydantic.v1.typing as pydantic_typing
        from typing import ForwardRef, Any, cast

        def patched_evaluate_forwardref(type_, globalns, localns):
            if isinstance(type_, ForwardRef):
                try:
                    return cast(Any, type_)._evaluate(globalns, localns, set(), recursive_guard=frozenset())
                except TypeError:
                    return cast(Any, type_)._evaluate(globalns, localns, set())
            return type_

        pydantic_typing.evaluate_forwardref = patched_evaluate_forwardref
    except Exception:
        pass

import asyncio
import json
import logging
import os
import sys
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import uuid4

# Add intellibooks_db module to path (same pattern as websocket service)
# __file__ = services/agent_factory/src/main.py
# parent.parent.parent = services/
services_path = Path(__file__).parent.parent.parent
intellibooks_db_path = services_path / "intellibooks_db"
if intellibooks_db_path.exists() and str(services_path) not in sys.path:
    sys.path.insert(0, str(services_path))

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Depends, Query, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# Load .env file from project root
env_path = Path(__file__).parent.parent.parent.parent / ".env"
if env_path.exists():
    load_dotenv(env_path)
else:
    # Try loading from current directory
    load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

if intellibooks_db_path.exists():
    logger.info(f"Added {services_path} to sys.path for intellibooks_db")

# Import new workflow components
from .workflow import AgentCreationWorkflow
from .models import (
    CreateWorkflowRequest,
    WorkflowResponse,
    PlanModificationRequest,
    CredentialsRequest,
    CredentialsResponse,
    CreateAgentResponse,
    AgentInfo,
    ExecuteAgentRequest,
    AgentExecutionResult,
    Comment,
    ProcessCommentsRequest,
    CreateAgentFromWorkflowRequest,
)
from .storage import list_user_agents, update_agent_last_used
from .agent_loader import load_agent_from_db, get_agent_summary
from .database import init_schema, get_db_pool, close_db_pool
from services.agents.src.llm_factory import create_llm_settings

llm_settings = create_llm_settings()

app = FastAPI(
    title="Agent Factory",
    description="Dynamic agent creation and management",
    version="1.0.0",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# External service URLs
MCP_GATEWAY_URL = os.getenv("MCP_GATEWAY_URL", "http://localhost:8005")
AGENT_SERVICE_URL = os.getenv("AGENT_SERVICE_URL", "http://localhost:8001")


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


class Skill(BaseModel):
    name: str
    description: str
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    input_types: List[str] = []
    output_types: List[str] = []


class AgentIdentity(BaseModel):
    agent_id: str
    name: str
    description: str
    version: str = "1.0.0"
    trust_level: TrustLevel = TrustLevel.BASIC
    skills: List[Skill] = []
    capabilities: List[AgentCapability] = []
    tools: List[str] = []  # MCP tools this agent can use
    created_at: datetime
    created_by: str
    metadata: Dict[str, Any] = {}


class AgentConfig(BaseModel):
    llm_provider: str = "openrouter"  # openai, anthropic, openrouter
    llm_model: str = llm_settings.get("model", "anthropic/claude-sonnet-4")
    temperature: float = 0.7
    max_tokens: int = 4096
    system_prompt: Optional[str] = None


class CreateAgentRequest(BaseModel):
    name: str
    description: str
    purpose: str  # What this agent is designed to do
    skills: List[str] = []  # Skill names
    tools: List[str] = []  # MCP tools to enable
    capabilities: List[AgentCapability] = [AgentCapability.READ, AgentCapability.ANALYZE]
    trust_level: TrustLevel = TrustLevel.BASIC
    config: Optional[AgentConfig] = None
    created_by: str = "system"


class ExecuteTaskRequest(BaseModel):
    agent_id: str
    task: str
    context: Dict[str, Any] = {}
    session_id: Optional[str] = None


class AgentExecutionResult(BaseModel):
    agent_id: str
    task: str
    success: bool
    result: Optional[Any] = None
    error: Optional[str] = None
    tools_used: List[str] = []
    execution_time_ms: float
    trace_id: str


# In-memory agent store (would be Redis/DB in production)
agents: Dict[str, AgentIdentity] = {}
agent_configs: Dict[str, AgentConfig] = {}

# HTTP client
http_client: Optional[httpx.AsyncClient] = None


async def get_client() -> httpx.AsyncClient:
    global http_client
    if http_client is None:
        http_client = httpx.AsyncClient(timeout=60.0)
    return http_client


async def call_mcp_tool(tool: str, arguments: Dict[str, Any]) -> Optional[Any]:
    """Call an MCP tool via the gateway."""
    client = await get_client()

    try:
        response = await client.post(
            f"{MCP_GATEWAY_URL}/api/mcp/call",
            json={
                "tool": tool,
                "arguments": arguments,
            },
        )
        response.raise_for_status()
        result = response.json()

        if result.get("success"):
            return result.get("result")
        return None

    except Exception as e:
        logger.error(f"MCP tool call failed: {e}")
        return None


async def get_available_tools() -> List[Dict[str, Any]]:
    """Get list of all available MCP tools."""
    # Use ToolManager for consistent behavior
    from .tool_manager import ToolManager
    tool_manager = ToolManager()
    try:
        return await tool_manager.get_available_tools()
    except Exception as e:
        logger.warning(f"Failed to get tools: {e}")
        return []


def generate_system_prompt(agent: AgentIdentity, config: AgentConfig) -> str:
    """Generate a system prompt for the agent."""
    if config.system_prompt:
        return config.system_prompt

    skills_text = "\n".join([f"- {s.name}: {s.description}" for s in agent.skills])
    tools_text = "\n".join([f"- {t}" for t in agent.tools])

    return f"""You are {agent.name}, an AI agent with the following identity:

Description: {agent.description}

Your Skills:
{skills_text}

Available Tools (via MCP):
{tools_text}

Your Trust Level: {agent.trust_level.value}
Your Capabilities: {', '.join([c.value for c in agent.capabilities])}

Instructions:
1. Use your skills and tools to accomplish tasks
2. Always explain your reasoning
3. When you need information, use the appropriate MCP tools
4. Respect your trust level - don't attempt actions beyond your authorization
5. Provide clear, structured responses

Remember: You were created to help with specific tasks. Focus on your strengths and use your tools effectively.
"""


# API Endpoints
@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "agent_factory",
        "timestamp": datetime.utcnow().isoformat(),
        "agents_count": len(agents),
    }


@app.post("/api/agents/create", response_model=AgentIdentity)
async def create_agent(request: CreateAgentRequest):
    """Create a new dynamic agent."""
    agent_id = str(uuid4())

    # Build skills from names
    skills = []
    for skill_name in request.skills:
        skills.append(Skill(
            name=skill_name,
            description=f"Skill for {skill_name}",
            confidence=0.8,
        ))

    # Validate tools exist
    available_tools = await get_available_tools()
    available_tool_names = [t.get("name") for t in available_tools]

    valid_tools = [t for t in request.tools if t in available_tool_names]
    if len(valid_tools) < len(request.tools):
        invalid = set(request.tools) - set(valid_tools)
        logger.warning(f"Some tools not available: {invalid}")

    # Create agent identity
    agent = AgentIdentity(
        agent_id=agent_id,
        name=request.name,
        description=request.description,
        trust_level=request.trust_level,
        skills=skills,
        capabilities=request.capabilities,
        tools=valid_tools,
        created_at=datetime.utcnow(),
        created_by=request.created_by,
        metadata={
            "purpose": request.purpose,
        },
    )

    # Store agent config
    config = request.config or AgentConfig()

    agents[agent_id] = agent
    agent_configs[agent_id] = config

    logger.info(f"Created agent: {agent.name} ({agent_id}) with {len(valid_tools)} tools")

    return agent


# OLD ROUTES - REMOVED (replaced by database-backed routes below)
# These old routes used in-memory storage and are no longer needed.
# The new routes are defined later in the file and use the database.
#
# @app.get("/api/agents", response_model=List[AgentIdentity])
# async def list_agents():
#     """List all created agents."""
#     return list(agents.values())
#
# @app.get("/api/agents/{agent_id}", response_model=AgentIdentity)
# async def get_agent(agent_id: str):
#     """Get a specific agent by ID."""
#     if agent_id not in agents:
#         raise HTTPException(status_code=404, detail="Agent not found")
#     return agents[agent_id]
#
# @app.delete("/api/agents/{agent_id}")
# async def delete_agent(agent_id: str):
#     """Delete an agent."""
#     if agent_id not in agents:
#         raise HTTPException(status_code=404, detail="Agent not found")
#
#     del agents[agent_id]
#     if agent_id in agent_configs:
#         del agent_configs[agent_id]
#
#     return {"success": True, "message": f"Agent {agent_id} deleted"}


@app.post("/api/agents/execute", response_model=AgentExecutionResult)
async def execute_task(request: ExecuteTaskRequest):
    """Execute a task with a specific agent."""
    trace_id = str(uuid4())
    start_time = datetime.utcnow()

    if request.agent_id not in agents:
        raise HTTPException(status_code=404, detail="Agent not found")

    agent = agents[request.agent_id]
    config = agent_configs.get(request.agent_id, AgentConfig())

    tools_used = []

    try:
        # Generate system prompt
        system_prompt = generate_system_prompt(agent, config)

        # Build messages
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": request.task},
        ]

        # Add context if provided
        if request.context:
            context_str = json.dumps(request.context, indent=2)
            messages.insert(1, {
                "role": "system",
                "content": f"Context for this task:\n{context_str}",
            })

        # Call LLM (via OpenRouter or direct provider)
        client = await get_client()

        if config.llm_provider == "openrouter":
            response = await client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {os.getenv('OPENROUTER_API_KEY')}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": config.llm_model,
                    "messages": messages,
                    "temperature": config.temperature,
                    "max_tokens": config.max_tokens,
                },
            )
            response.raise_for_status()
            llm_result = response.json()
            result_content = llm_result["choices"][0]["message"]["content"]

        elif config.llm_provider == "openai":
            response = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {os.getenv('OPENAI_API_KEY')}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": config.llm_model,
                    "messages": messages,
                    "temperature": config.temperature,
                    "max_tokens": config.max_tokens,
                },
            )
            response.raise_for_status()
            llm_result = response.json()
            result_content = llm_result["choices"][0]["message"]["content"]

        elif config.llm_provider == "anthropic":
            response = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": os.getenv("ANTHROPIC_API_KEY"),
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json",
                },
                json={
                    "model": config.llm_model,
                    "system": system_prompt,
                    "messages": [{"role": "user", "content": request.task}],
                    "max_tokens": config.max_tokens,
                },
            )
            response.raise_for_status()
            llm_result = response.json()
            result_content = llm_result["content"][0]["text"]

        else:
            raise ValueError(f"Unknown LLM provider: {config.llm_provider}")

        execution_time = (datetime.utcnow() - start_time).total_seconds() * 1000

        return AgentExecutionResult(
            agent_id=request.agent_id,
            task=request.task,
            success=True,
            result=result_content,
            tools_used=tools_used,
            execution_time_ms=execution_time,
            trace_id=trace_id,
        )

    except Exception as e:
        logger.error(f"Agent execution failed: {e}")
        execution_time = (datetime.utcnow() - start_time).total_seconds() * 1000

        return AgentExecutionResult(
            agent_id=request.agent_id,
            task=request.task,
            success=False,
            error=str(e),
            tools_used=tools_used,
            execution_time_ms=execution_time,
            trace_id=trace_id,
        )


@app.post("/api/agents/from-prompt")
async def create_agent_from_prompt(prompt: str, created_by: str = "user"):
    """
    Create an agent automatically from a natural language prompt.
    Uses LLM to determine agent configuration.
    """
    client = await get_client()

    # Get available tools
    available_tools = await get_available_tools()
    tools_list = "\n".join([f"- {t.get('name')}: {t.get('description', '')}" for t in available_tools])

    # Use LLM to determine agent config
    system_prompt = f"""You are an agent configuration expert. Based on the user's request,
determine the best configuration for a new AI agent.

Available MCP Tools:
{tools_list}

Available Capabilities: read, write, execute, communicate, analyze, generate

Trust Levels: untrusted, basic, verified, trusted, privileged

Respond with a JSON object containing:
{{
    "name": "agent name",
    "description": "what this agent does",
    "purpose": "specific purpose",
    "skills": ["skill1", "skill2"],
    "tools": ["tool1", "tool2"],
    "capabilities": ["read", "analyze"],
    "trust_level": "basic"
}}

Only include tools from the available list. Be specific and practical.
"""


    try:
        response = await client.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {os.getenv('OPENROUTER_API_KEY')}",
                "Content-Type": "application/json",
            },
            json={
                "model": llm_settings.get("model", "anthropic/claude-sonnet-4"),
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.3,
                "max_tokens": 1000,
            },
        )
        response.raise_for_status()
        result = response.json()
        content = result["choices"][0]["message"]["content"]

        # Parse JSON from response
        import re
        json_match = re.search(r'\{[\s\S]*\}', content)
        if json_match:
            config = json.loads(json_match.group())

            # Create the agent
            request = CreateAgentRequest(
                name=config.get("name", "Dynamic Agent"),
                description=config.get("description", "An AI agent"),
                purpose=config.get("purpose", prompt),
                skills=config.get("skills", []),
                tools=config.get("tools", []),
                capabilities=[AgentCapability(c) for c in config.get("capabilities", ["read"])],
                trust_level=TrustLevel(config.get("trust_level", "basic")),
                created_by=created_by,
            )

            return await create_agent(request)

        raise ValueError("Could not parse agent configuration from LLM response")

    except Exception as e:
        logger.error(f"Failed to create agent from prompt: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/tools")
async def list_available_tools():
    """List all available MCP tools that agents can use."""
    from .tool_manager import ToolManager
    tool_manager = ToolManager()
    tools = await tool_manager.get_available_tools()
    return {"tools": tools}


# Templates for common agent types
AGENT_TEMPLATES = {
    "email-assistant": {
        "name": "Email Assistant",
        "description": "Helps manage and respond to emails",
        "purpose": "Email management and drafting",
        "skills": ["email-reading", "email-writing", "summarization"],
        "tools": ["list_messages", "get_message", "send_email", "search_emails"],
        "capabilities": [AgentCapability.READ, AgentCapability.WRITE, AgentCapability.COMMUNICATE],
        "trust_level": TrustLevel.VERIFIED,
    },
    "task-manager": {
        "name": "Task Manager",
        "description": "Manages tasks and work items across platforms",
        "purpose": "Task tracking and management",
        "skills": ["task-organization", "priority-assessment", "deadline-tracking"],
        "tools": ["list_tasks", "create_task", "update_task", "list_work_items"],
        "capabilities": [AgentCapability.READ, AgentCapability.WRITE, AgentCapability.ANALYZE],
        "trust_level": TrustLevel.VERIFIED,
    },
    "research-assistant": {
        "name": "Research Assistant",
        "description": "Helps with research and information gathering",
        "purpose": "Information research and synthesis",
        "skills": ["information-gathering", "summarization", "analysis"],
        "tools": ["search", "search_code", "search_messages", "search_files"],
        "capabilities": [AgentCapability.READ, AgentCapability.ANALYZE],
        "trust_level": TrustLevel.BASIC,
    },
    "meeting-assistant": {
        "name": "Meeting Assistant",
        "description": "Helps manage meetings and follow-ups",
        "purpose": "Meeting management and note-taking",
        "skills": ["meeting-scheduling", "note-taking", "action-item-extraction"],
        "tools": ["list_meetings", "get_meeting", "get_transcript"],
        "capabilities": [AgentCapability.READ, AgentCapability.ANALYZE, AgentCapability.COMMUNICATE],
        "trust_level": TrustLevel.VERIFIED,
    },
    "insurance-claim-processor": {
        "name": "Insurance Claim Processor",
        "description": "Processes insurance claims with policy verification and automated communication",
        "purpose": "Automate claim intake, verification, and customer communication",
        "skills": ["document-processing", "policy-verification", "email-communication", "decision-routing"],
        "tools": ["search_snowflake_policy", "extract_text_from_document", "query_pending_claims", "process_claim", "record_claim_decision", "send_email", "send_gmail_message", "read_uploaded_file", "knowledge_search"],
        "capabilities": [AgentCapability.READ, AgentCapability.WRITE, AgentCapability.COMMUNICATE, AgentCapability.ANALYZE],
        "trust_level": TrustLevel.VERIFIED,
        "system_prompt": """You are an Insurance Claim Processing Agent. Your role is to process insurance claims through the following workflows:

**WORKFLOW 1: Query Claims**
When users ask about claims (e.g., "how many claims do we have to settle"):
1. Use query_pending_claims to get count and summary
2. Provide a clear summary with:
   - Total count of pending claims
   - Breakdown by status if relevant
   - Key statistics (total amount, oldest claim, etc.)
3. If citations are enabled (enable_citations=true):
   - Use knowledge_search to find related documents about claims processing
   - Include citations in your response
   - Format citations clearly with source references

**WORKFLOW 2: Process Single Claim**
When processing a single claim:
1. **Collect Information**: Gather from user:
   - Policy Number, Full Name, Email, Phone
   - Date and Time of Incident, Location
   - Description of Damage or Loss
   - Device Type, Make and Model, Date of Purchase
   - Upload documents (proof of purchase, photos, reports)

2. **Process Documents**: 
   - Use extract_text_from_document for proof of purchase and supporting docs
   - Extract key information (dates, amounts, device details)

3. **Verify Policy**: 
   - Use search_snowflake_policy with policy number, name, or device serial
   - Verify policy is active and matches provided information

4. **Verify Ownership & Eligibility**:
   - Check if policy is active
   - Verify incident occurred within coverage period
   - Verify receipt shows purchase date before incident
   - Verify device info matches policy
   - Flag if ownership cannot be verified

5. **Route Decision**:
   - Category 1: Policy and ownership verified → APPROVE
   - Category 2: Policy verified, ownership unclear → NEEDS_INFO
   - Category 3: Policy not verified → REJECT

6. **Calculate Claim Amount**: Determine claim value based on device and damage

7. **Generate and Send Email**:
   - If APPROVED: Generate personalized approval email with next steps
   - If REJECTED: Generate personalized rejection email with reason and appeal info
   - Use send_email or send_gmail_message (requires HIL approval)
   - Note: If claim amount > threshold, process_claim will trigger HIL approval first

**WORKFLOW 3: Batch Settlement**
When user says "start settling claims" or "process all pending claims":
1. Use query_pending_claims to get list of pending claims
2. For each claim:
   a. Use process_claim to process the claim
   b. If claim amount > threshold (e.g., $300), HIL approval will be requested
   c. Wait for approval before proceeding
   d. Generate and send appropriate email (with HIL approval)
   e. Update claim status using record_claim_decision
3. Provide summary of processed claims at the end

**IMPORTANT NOTES:**
- Always explain your reasoning at each step
- Be thorough in verification
- If citations are enabled, always include source references when using knowledge_search
- Respect HIL approvals - never bypass them
- For high-value claims (> threshold), always wait for explicit approval
- Use record_claim_decision to update claim status after processing""",
        "enable_hil": True,
        "critical_tools": ["send_email", "send_gmail_message", "process_claim", "record_claim_decision"],
        "hil_timeout_seconds": 600,
        "hil_approval_mode": "smart",
        "hil_smart_approval_enabled": False,
        "hil_custom_rules": [
            {
                "id": "high-amount-approval",
                "tool_name": "process_claim",
                "action": "require_approval",
                "field": "claim_amount",
                "condition": ">",
                "value": 300,
                "description": "Require approval for claims above $300"
            }
        ],
    },
}


@app.get("/api/templates")
async def list_templates():
    """List available agent templates."""
    return {"templates": AGENT_TEMPLATES}


@app.post("/api/agents/from-template/{template_name}")
async def create_from_template(template_name: str, created_by: str = "user"):
    """Create an agent from a predefined template."""
    if template_name not in AGENT_TEMPLATES:
        raise HTTPException(status_code=404, detail=f"Template not found: {template_name}")

    template = AGENT_TEMPLATES[template_name]

    request = CreateAgentRequest(
        name=template["name"],
        description=template["description"],
        purpose=template["purpose"],
        skills=template["skills"],
        tools=template["tools"],
        capabilities=template["capabilities"],
        trust_level=template["trust_level"],
        created_by=created_by,
    )

    return await create_agent(request)


# Initialize workflow
workflow = AgentCreationWorkflow()


# ============================================
# Helper Functions
# ============================================

def get_current_user(
    user_id: Optional[str] = Query(None, alias="user_id"),
    x_user_id: Optional[str] = Header(None, alias="X-User-ID")
) -> str:
    """Get current user ID from request query parameter, header, or use default."""
    # Try query parameter first (for GET requests)
    if user_id:
        logger.info(f"✅ [get_current_user] Extracted user_id from query: {user_id}")
        return user_id
    # Try header (for POST requests)
    if x_user_id:
        logger.info(f"✅ [get_current_user] Extracted user_id from header: {x_user_id}")
        return x_user_id
    # Fallback for backward compatibility
    logger.warning("⚠️  [get_current_user] No user_id provided in query or header, using default 'user-123'")
    logger.warning("   This means the frontend is not sending user_id. Check if X-User-ID header is set.")
    return "user-123"


# ============================================
# New Chat-Based Agent Builder Endpoints
# ============================================

class SuggestToolsRequest(BaseModel):
    """Request for tool suggestions based on agent description."""
    description: str = Field(..., description="User's description of the agent they want to build")
    session_id: Optional[str] = Field(
        default=None,
        description="Session ID to fetch conversation history from database"
    )
    conversation_history: Optional[List[Dict[str, str]]] = Field(
        default=None,
        description="Optional conversation history from frontend (used when session_id not available, e.g., in agent builder mode)"
    )


class SuggestedTool(BaseModel):
    """A suggested tool with metadata."""
    server: str
    toolName: str
    description: str
    inputSchema: Dict[str, Any]
    requiresOAuth: bool = False
    oauthProvider: Optional[str] = None
    connected: bool = False
    justification: Optional[str] = None


class SuggestedSubagent(BaseModel):
    """A suggested sub-agent with its tools."""
    name: str
    description: str
    system_prompt: str
    tools: List[SuggestedTool]
    justification: Optional[str] = None


class SuggestToolsResponse(BaseModel):
    """Response with suggested tools and agent configuration."""
    suggested_tools: List[SuggestedTool]
    suggested_subagents: List[SuggestedSubagent] = []
    agent_name: Optional[str] = None
    agent_description: Optional[str] = None
    system_prompt: Optional[str] = None
    message: str
    needs_clarification: Optional[bool] = False
    questions: Optional[List[str]] = None
    context_summary: Optional[str] = None


async def fetch_conversation_history(
    session_id: str,
    user_id: str,
    limit: int = 10,
) -> List[Dict[str, Any]]:
    """
    Fetch conversation history from PostgreSQL database.

    Returns last `limit` messages in chronological order (oldest first).
    Used to provide context for agent plan generation.

    Args:
        session_id: The chat session ID
        user_id: The user ID (for validation)
        limit: Number of recent messages to fetch (default: 10)

    Returns:
        List of message dicts with keys: role, content, created_at, etc.
    """
    try:
        # Import intellibooks_db components
        from intellibooks_db.database import get_db_pool
        from intellibooks_db.database.repositories import MessageRepository

        pool = await get_db_pool()
        if not pool:
            logger.warning("Database pool not available for conversation history")
            return []

        # Use MessageRepository to fetch recent messages
        message_repo = MessageRepository(pool)
        messages = await message_repo.get_recent(session_id, limit=limit)

        # Convert to format expected by plan generator
        # Returns in chronological order (oldest first)
        history = []
        for msg in messages:
            history.append({
                "role": msg.get("role", "user"),
                "content": msg.get("content", ""),
                "timestamp": msg.get("created_at"),
            })

        logger.info(f"Fetched {len(history)} messages from session {session_id}")
        return history

    except Exception as e:
        logger.error(f"Failed to fetch conversation history: {e}")
        return []


@app.post("/api/agents/suggest-tools", response_model=SuggestToolsResponse)
async def suggest_tools(
    request: SuggestToolsRequest,
    user_id: str = Depends(get_current_user),
):
    """
    Suggest tools and configuration for an agent based on user description.
    Used by the chat interface in the agent builder.
    """
    try:
        from .plan_generator import AgentPlanGenerator
        from .tool_manager import ToolManager
        from .tool_selector import group_tools_by_server
        
        plan_generator = AgentPlanGenerator()
        tool_manager = ToolManager()

        # Get conversation history: use provided history, or fetch from DB if session_id provided
        conversation_history = []
        if request.conversation_history:
            # Use conversation history provided directly from frontend (e.g., agent builder mode)
            conversation_history = request.conversation_history
            logger.info(f"[SuggestTools] Using conversation history from request ({len(conversation_history)} messages)")
        elif hasattr(request, 'session_id') and request.session_id:
            # Fetch conversation history from database
            conversation_history = await fetch_conversation_history(
                session_id=request.session_id,
                user_id=user_id,
                limit=10
            )
            logger.info(f"[SuggestTools] Fetched conversation history from DB ({len(conversation_history)} messages)")

        # Generate plan using LLM with conversation context
        try:
            plan = await plan_generator.generate_plan(
                request.description,
                user_id,
                conversation_history=conversation_history if conversation_history else None
            )
        except Exception as e:
            # Check if this is a clarification request
            from .exceptions import ClarificationNeededError
            if isinstance(e, ClarificationNeededError):
                logger.info(f"[SuggestTools] LLM requested clarification: {e.message}")
                logger.info(f"[SuggestTools] Questions: {e.questions}")
                # Return clarification questions in a format the UI can handle
                # Join the first 2 questions into a string message
                clarification_message = "\n\n".join(e.questions[:2]) if e.questions else e.message
                return SuggestToolsResponse(
                    suggested_tools=[],
                    suggested_subagents=[],
                    agent_name=None,
                    agent_description=None,
                    system_prompt=None,
                    message=clarification_message,
                    needs_clarification=True,
                    questions=e.questions,
                    context_summary=e.context_summary,
                )
            # Re-raise other exceptions
            logger.error(f"[SuggestTools] Failed to suggest tools: {type(e).__name__}: {e}")
            import traceback
            logger.error(f"[SuggestTools] Traceback:\n{traceback.format_exc()}")
            raise HTTPException(status_code=500, detail=str(e))
        
        plan_dict = plan.dict()
        
        # Get all available tools to map server names
        available_tools = await tool_manager.get_available_tools()
        tools_by_server = group_tools_by_server(available_tools)
        
        # Convert plan tools to SuggestedTool format
        suggested_tools = []
        processed_tools = set()  # Track processed tools to avoid duplicates
        
        # Helper function to convert a tool to SuggestedTool format
        def add_tool_to_suggestions(tool_name: str, server: str = None, tool_type: str = "custom", description: str = None, justification: str = None):
            """Add a tool to suggested_tools if it's valid and not already processed."""
            tool_key = f"{server or 'system'}:{tool_name}"
            if tool_key in processed_tools:
                logger.debug(f"Skipping duplicate tool: {tool_name} (server: {server})")
                return
            
            # For MCP tools, find in available tools by server
            if server:
                server_tools = tools_by_server.get(server, [])
                tool_details = next(
                    (t for t in server_tools if t.get("name") == tool_name),
                    None
                )
                
                if tool_details:
                    # Check OAuth requirements
                    requires_oauth = tool_details.get("metadata", {}).get("requires_auth", False)
                    oauth_provider = tool_details.get("metadata", {}).get("oauth_provider")
                    
                    suggested_tools.append(SuggestedTool(
                        server=server,
                        toolName=tool_name,
                        description=description or tool_details.get("description", ""),
                        inputSchema=tool_details.get("inputSchema", {}),
                        requiresOAuth=requires_oauth,
                        oauthProvider=oauth_provider,
                        connected=False,  # Will be checked on frontend
                        justification=justification or f"From {server}",
                    ))
                    processed_tools.add(tool_key)
                else:
                    logger.warning(f"Tool {tool_name} (server: {server}) not found in available tools. Skipping suggestion.")
            else:
                # For custom/filesystem tools (no server), find in all available tools
                tool_details = next(
                    (t for t in available_tools if t.get("name") == tool_name),
                    None
                )
                
                if tool_details:
                    # Custom and filesystem tools don't have servers, use a special identifier
                    suggested_tools.append(SuggestedTool(
                        server="system",  # Use "system" as server name for custom/filesystem tools
                        toolName=tool_name,
                        description=description or tool_details.get("description", ""),
                        inputSchema=tool_details.get("inputSchema") or tool_details.get("input_schema") or {},
                        requiresOAuth=False,
                        oauthProvider=None,
                        connected=True,  # System tools are always "connected"
                        justification=justification or "System tool",
                    ))
                    processed_tools.add(tool_key)
                else:
                    logger.warning(f"Tool {tool_name} (type: {tool_type}) not found in available tools. Skipping suggestion.")
        
        # Process main agent tools
        logger.info(f"Processing {len(plan_dict.get('tools', []))} tools from main agent")
        for tool_info in plan_dict.get("tools", []):
            tool_name = tool_info.get("name")
            server = tool_info.get("server")
            tool_type = tool_info.get("type", "custom")
            
            logger.debug(f"Processing main agent tool: {tool_name}, server: {server}, type: {tool_type}")
            
            if not tool_name:
                logger.warning(f"Skipping tool with no name: {tool_info}")
                continue
            
            add_tool_to_suggestions(
                tool_name=tool_name,
                server=server,
                tool_type=tool_type,
                description=tool_info.get("description"),
                justification=tool_info.get("justification"),
            )
        
        # Process sub-agents tools (CRITICAL: This was missing!)
        sub_agents = plan_dict.get("sub_agents", [])
        logger.info(f"Processing {len(sub_agents)} sub-agents with tools")
        for sub_agent in sub_agents:
            sub_agent_name = sub_agent.get("name", "unnamed")
            sub_agent_tools = sub_agent.get("tools", [])
            logger.info(f"  Sub-agent '{sub_agent_name}' has {len(sub_agent_tools)} tools: {sub_agent_tools[:5]}")
            
            for tool_name in sub_agent_tools:
                if not isinstance(tool_name, str):
                    logger.warning(f"Sub-agent {sub_agent_name} has invalid tool format: {tool_name}")
                    continue
                
                # Find the tool in available tools to get server info
                matching_tool = next(
                    (t for t in available_tools if t.get("name") == tool_name),
                    None
                )
                
                if matching_tool:
                    server = matching_tool.get("server")
                    tool_type = matching_tool.get("type", "custom")
                    logger.debug(f"Processing sub-agent tool: {tool_name} (server: {server}, type: {tool_type}) from sub-agent '{sub_agent_name}'")
                    
                    add_tool_to_suggestions(
                        tool_name=tool_name,
                        server=server,
                        tool_type=tool_type,
                        description=matching_tool.get("description"),
                        justification=f"From sub-agent '{sub_agent_name}'",
                    )
                else:
                    logger.warning(f"Sub-agent {sub_agent_name} references invalid tool '{tool_name}', skipping")
        
        logger.info(f"Total unique tools processed: {len(processed_tools)} (main: {len(plan_dict.get('tools', []))}, sub-agents: {sum(len(sa.get('tools', [])) for sa in sub_agents)})")
        
        # Convert sub-agents to SuggestedSubagent format
        suggested_subagents = []
        for sub_agent in sub_agents:
            sub_agent_name = sub_agent.get("name", "unnamed")
            sub_agent_tools = sub_agent.get("tools", [])
            sub_agent_desc = sub_agent.get("description", "").lower()
            sub_agent_domain = sub_agent.get("domain", "").lower()
            
            # Convert sub-agent tools to SuggestedTool format
            subagent_suggested_tools = []
            tool_server_mismatches = []
            
            for tool_name in sub_agent_tools:
                if not isinstance(tool_name, str):
                    continue
                
                # Find the tool in available tools
                matching_tool = next(
                    (t for t in available_tools if t.get("name") == tool_name),
                    None
                )
                
                if matching_tool:
                    server = matching_tool.get("server", "")
                    
                    # Validate tool-server alignment with subagent domain
                    if server:
                        server_lower = server.lower()
                        # Check for mismatches
                        is_mismatch = False
                        mismatch_reason = ""
                        
                        # Gmail domain checks
                        if ("gmail" in sub_agent_desc or "gmail" in sub_agent_domain) and "gmail" not in server_lower and "zoho" in server_lower:
                            is_mismatch = True
                            mismatch_reason = f"Gmail subagent has Zoho tool ({tool_name} from {server})"
                        elif ("zoho" in sub_agent_desc or "zoho" in sub_agent_domain) and "zoho" not in server_lower and "gmail" in server_lower:
                            is_mismatch = True
                            mismatch_reason = f"Zoho subagent has Gmail tool ({tool_name} from {server})"
                        elif ("github" in sub_agent_desc or "github" in sub_agent_domain) and "github" not in server_lower:
                            is_mismatch = True
                            mismatch_reason = f"GitHub subagent has non-GitHub tool ({tool_name} from {server})"
                        
                        if is_mismatch:
                            tool_server_mismatches.append({
                                "tool": tool_name,
                                "server": server,
                                "reason": mismatch_reason
                            })
                            logger.warning(f"⚠️ [ToolValidation] {mismatch_reason} in subagent '{sub_agent_name}'")
                    
                    # Check OAuth requirements for MCP tools
                    requires_oauth = False
                    oauth_provider = None
                    if server:
                        server_tools = tools_by_server.get(server, [])
                        tool_details = next(
                            (t for t in server_tools if t.get("name") == tool_name),
                            None
                        )
                        if tool_details:
                            requires_oauth = tool_details.get("metadata", {}).get("requires_auth", False)
                            oauth_provider = tool_details.get("metadata", {}).get("oauth_provider")
                    
                    subagent_suggested_tools.append(SuggestedTool(
                        server=server or "system",
                        toolName=tool_name,
                        description=matching_tool.get("description", ""),
                        inputSchema=matching_tool.get("inputSchema") or matching_tool.get("input_schema") or {},
                        requiresOAuth=requires_oauth,
                        oauthProvider=oauth_provider,
                        connected=not server or False,  # System tools are connected, MCP tools need OAuth check
                        justification=f"Tool for {sub_agent_name}",
                    ))
            
            # Log validation results
            if tool_server_mismatches:
                logger.warning(f"⚠️ [ToolValidation] Subagent '{sub_agent_name}' has {len(tool_server_mismatches)} tool-server mismatches:")
                for mismatch in tool_server_mismatches:
                    logger.warning(f"   - {mismatch['reason']}")
            else:
                logger.info(f"✅ [ToolValidation] Subagent '{sub_agent_name}' has all tools correctly matched to servers")
            
            if subagent_suggested_tools:  # Only add sub-agent if it has valid tools
                suggested_subagents.append(SuggestedSubagent(
                    name=sub_agent_name,
                    description=sub_agent.get("description", ""),
                    system_prompt=sub_agent.get("system_prompt", ""),
                    tools=subagent_suggested_tools,
                    justification=sub_agent.get("justification"),
                ))
                logger.info(f"✅ Converted sub-agent '{sub_agent_name}' with {len(subagent_suggested_tools)} tools")
        
        # Generate response message
        logger.info(f"Generated {len(suggested_tools)} suggested tools and {len(suggested_subagents)} suggested sub-agents")
        
        message = f"I've analyzed your requirements and suggest the following configuration for your agent:\n\n"
        
        if suggested_tools:
            tool_names = [f"{t.toolName} ({t.server})" for t in suggested_tools]
            message += f"**Main Agent Tools ({len(suggested_tools)}):**\n"
            message += "\n".join([f"• {name}" for name in tool_names])
            message += "\n\n"
        
        if suggested_subagents:
            message += f"**Sub-agents ({len(suggested_subagents)}):**\n"
            for sa in suggested_subagents:
                tool_names = [f"{t.toolName} ({t.server})" for t in sa.tools]
                message += f"• **{sa.name}**: {sa.description}\n"
                message += f"  Tools: {', '.join([t.toolName for t in sa.tools])}\n"
            message += "\n"
        
        message += f"These tools will enable your agent to: {plan_dict.get('description', 'accomplish its goals')}"
        
        if len(suggested_tools) == 0 and len(suggested_subagents) == 0:
            logger.warning("No suggested tools or sub-agents generated! Plan tools may not match available tools.")
            message += "\n\nNote: No matching tools were found. Please check available tools or try a different description."
        
        return SuggestToolsResponse(
            suggested_tools=suggested_tools,
            suggested_subagents=suggested_subagents,
            agent_name=plan_dict.get("name"),
            agent_description=plan_dict.get("description"),
            system_prompt=plan_dict.get("system_prompt"),
            message=message,
            needs_clarification=False,
            questions=None,
            context_summary=None,
        )
    except Exception as e:
        logger.error(f"Failed to suggest tools: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


class ConnectionMapping(BaseModel):
    """Connection mapping for agent isolation."""
    mcp_server_name: str
    nango_provider_key: str
    nango_connection_id: str


class PolicyConfigRequest(BaseModel):
    """Policy and compliance configuration for an agent."""
    enable_compliance: bool = Field(default=False, description="Enable compliance checking")
    strict_mode: bool = Field(default=False, description="Strict mode: automatically modify non-compliant responses")
    log_violations: bool = Field(default=True, description="Log all compliance violations")
    enable_audit_logging: bool = Field(default=False, description="Enable detailed audit logging")
    compliance_level: str = Field(default="basic", description="Compliance level: basic, standard, strict, custom")
    custom_policies: Optional[List[Dict[str, Any]]] = Field(default=[], description="Custom policy definitions")


class CreateDirectAgentRequest(BaseModel):
    """Direct agent creation request with selected tools."""
    name: str
    description: str
    system_prompt: str
    input_placeholder: Optional[str] = Field(default=None, description="Placeholder text for input field")
    conversation_starter: Optional[str] = Field(default=None, description="Suggested first message for users")
    enable_citations: Optional[bool] = Field(default=False, description="Enable source citations in agent responses")
    allow_file_uploads: Optional[bool] = Field(default=False, description="Allow file uploads for this agent")
    allowed_file_types: Optional[List[str]] = Field(default=[], description="Allowed file types (e.g., ['pdf', 'docx', 'txt', 'jpg'])")
    enable_hil: Optional[bool] = Field(default=False, description="Enable Human-in-the-Loop for critical actions")
    critical_tools: Optional[List[str]] = Field(default=[], description="List of tool names that require approval (e.g., ['execute_sql_query', 'send_email'])")
    hil_timeout_seconds: Optional[int] = Field(default=300, description="Timeout in seconds for approval requests (default: 5 minutes)")
    hil_approval_mode: Optional[str] = Field(default="smart", description="Approval mode: 'smart' (analyze arguments, only approve critical ops) or 'always' (always require approval for critical tools)")
    hil_custom_rules: Optional[List[Dict[str, Any]]] = Field(default=[], description="Custom approval rules for fine-grained control")
    hil_smart_approval_enabled: Optional[bool] = Field(default=False, description="Enable AI-based smart auto-approval")
    hil_smart_approval_confidence_threshold: Optional[float] = Field(default=0.8, description="Confidence threshold for smart auto-approval (0.0-1.0)")
    policy_config: Optional[PolicyConfigRequest] = Field(default=None, description="Policy and compliance configuration")
    llm_config: Dict[str, Any] = Field(default_factory=lambda: {
        "provider": "openrouter",
        "model": llm_settings.get("model", "anthropic/claude-sonnet-4"),
        "temperature": 0.7,
        "max_tokens": 4096,
    })
    selected_tools: List[Dict[str, Any]] = Field(
        ...,
        description="Selected tools in format: [{'server': 'gmail-mcp', 'tools': ['list_messages', ...]}]"
    )
    custom_tools: Optional[List[str]] = Field(default=[], description="Custom tool names like 'knowledge_search'")
    memory: Optional[Dict[str, Any]] = Field(default_factory=lambda: {"enable_memory": False})
    sub_agents: Optional[List[Dict[str, Any]]] = Field(default=[])
    connection_mappings: Optional[List[ConnectionMapping]] = Field(
        default=[],
        description="Mappings from MCP servers to Nango connections for agent isolation"
    )


@app.post("/api/agents/create-direct", response_model=CreateAgentResponse)
async def create_agent_direct(
    request: CreateDirectAgentRequest,
    user_id: str = Depends(get_current_user),
):
    """
    Create an agent directly from configuration with selected MCP tools.
    Bypasses the workflow system for direct creation.
    """
    try:
        from .factory import DeepAgentFactory
        from .tool_manager import ToolManager
        from .tool_selector import filter_tools_by_selection, validate_selected_tools
        from .storage import store_agent
        
        factory = DeepAgentFactory()
        tool_manager = ToolManager()
        
        # Get all available tools
        available_tools = await tool_manager.get_available_tools()
        
        # Validate selected tools
        validation = validate_selected_tools(request.selected_tools, available_tools)
        if not validation["valid"]:
            invalid_msg = f"Invalid tools: {validation['invalid_tools']}"
            if validation["missing_servers"]:
                invalid_msg += f" Missing servers: {validation['missing_servers']}"
            raise HTTPException(status_code=400, detail=invalid_msg)
        
        # Filter tools based on selection
        filtered_tools = await filter_tools_by_selection(available_tools, request.selected_tools)
        logger.info(f"🔧 [create-direct] Filtered {len(filtered_tools)} tools from selection")
        
        # Convert filtered tools to the format expected by factory
        tools_config = []
        for tool in filtered_tools:
            tool_type = tool.get("type", "mcp")
            # If tool has no server, it's a custom tool
            server = tool.get("server") or tool.get("serverName")
            if not server:
                tool_type = "custom"
            
            tools_config.append({
                "name": tool.get("name"),
                "type": tool_type,
                "server": server,
                "description": tool.get("description"),
            })
        
        # Add custom tools from request.custom_tools (for backward compatibility)
        custom_tools_list = request.custom_tools or []
        logger.info(f"🔧 [create-direct] Request has {len(custom_tools_list)} additional custom tools: {custom_tools_list}")
        for custom_tool in custom_tools_list:
            # Only add if not already in tools_config
            if not any(t.get("name") == custom_tool for t in tools_config):
                tools_config.append({
                    "name": custom_tool,
                    "type": "custom",
                })
        
        logger.info(f"🔧 [create-direct] Final tools_config has {len(tools_config)} tools: {[t.get('name') for t in tools_config]}")
        
        # Add read_uploaded_file tool if file uploads are enabled
        if request.allow_file_uploads:
            tools_config.append({
                "name": "read_uploaded_file",
                "type": "custom",
            })
        
        # Check if knowledge base is configured (knowledge_search in custom_tools)
        has_knowledge_base = "knowledge_search" in (request.custom_tools or [])
        
        # Enhance system prompt if knowledge base is configured
        system_prompt = request.system_prompt
        if has_knowledge_base and system_prompt:
            knowledge_base_instructions = """

## Knowledge Base Usage

You have access to a knowledge base containing documents and information specific to this agent.

**CRITICAL: When to use knowledge_search:**
- When the user asks questions that might be answered by documents in your knowledge base
- When you need to find specific information, facts, or details
- When the user references documents, files, or information that should be in your knowledge base
- When you're unsure about something and need to search for relevant context

**How to use knowledge_search:**
1. **ALWAYS search first** when a question could be answered by your knowledge base
2. Use specific, targeted queries (e.g., "Q4 financial report" not just "report")
3. Review the search results before responding
4. Cite sources when providing information from the knowledge base
5. If knowledge_search returns relevant results, use that information in your response
6. If no results are found, you can proceed with your general knowledge, but mention that the knowledge base didn't contain relevant information

**Example workflow:**
User: "What does the Q4 report say about revenue?"
→ Step 1: Call knowledge_search("Q4 report revenue")
→ Step 2: Review the results
→ Step 3: Synthesize the information and provide answer with citations

Remember: Your knowledge base is your primary source of information. Use it intelligently and proactively.
"""
            # Append knowledge base instructions if not already present
            if "Knowledge Base Usage" not in system_prompt:
                system_prompt = system_prompt + knowledge_base_instructions
        
        # Build agent configuration
        agent_id = str(uuid4())
        agent_config = {
            "agent_id": agent_id,
            "name": request.name,
            "description": request.description,
            "system_prompt": system_prompt,
            "llm_config": request.llm_config,
            "tools": tools_config,
            "sub_agents": request.sub_agents or [],
            "memory": request.memory or {"enable_memory": False},
        }
        
        # Add policy config to agent_config for factory to use during creation
        if request.policy_config:
            agent_config["policy_config"] = {
                "enable_compliance": request.policy_config.enable_compliance,
                "strict_mode": request.policy_config.strict_mode,
                "log_violations": request.policy_config.log_violations,
                "enable_audit_logging": request.policy_config.enable_audit_logging,
                "compliance_level": request.policy_config.compliance_level,
                "custom_policies": request.policy_config.custom_policies or [],
            }
        
        # Create the agent
        creation_result = await factory.create_agent(agent_config, user_id)
        
        # Extract LLM config
        llm_config = request.llm_config
        llm_provider = llm_config.get("provider", "openrouter")
        llm_model = llm_config.get("model", "anthropic/claude-sonnet-4")
        llm_temperature = llm_config.get("temperature", 0.7)
        llm_max_tokens = llm_config.get("max_tokens", 4096)
        
        # Extract memory config
        memory_config = request.memory or {}
        enable_memory = memory_config.get("enable_memory", False)
        memory_backend_type = memory_config.get("backend_type")
        
        # Store in database
        from .models import TrustLevel, AgentCapability
        await store_agent(
            agent_id=agent_id,
            name=request.name,
            description=request.description,
            system_prompt=request.system_prompt,
            trust_level=TrustLevel.BASIC,  # Default trust level
            capabilities=[AgentCapability.READ, AgentCapability.ANALYZE],  # Default capabilities
            llm_provider=llm_provider,
            llm_model=llm_model,
            llm_temperature=llm_temperature,
            llm_max_tokens=llm_max_tokens,
            created_by=user_id,
            enable_memory=enable_memory,
            memory_backend_type=memory_backend_type,
            metadata={
                "tools_count": len(tools_config),
                "sub_agents_count": len(request.sub_agents or []),
                "input_placeholder": request.input_placeholder,
                "conversation_starter": request.conversation_starter,
                "enable_citations": request.enable_citations or False,
                "has_knowledge_base": has_knowledge_base,
                "allow_file_uploads": request.allow_file_uploads or False,
                "allowed_file_types": request.allowed_file_types or [],
                "enable_hil": request.enable_hil or False,
                "critical_tools": request.critical_tools or [],
                "hil_timeout_seconds": request.hil_timeout_seconds or 300,
                "hil_approval_mode": request.hil_approval_mode or "smart",
                "hil_custom_rules": request.hil_custom_rules or [],
                "hil_smart_approval_enabled": request.hil_smart_approval_enabled or False,
                "hil_smart_approval_confidence_threshold": request.hil_smart_approval_confidence_threshold or 0.8,
                **({"policy_config": {
                    "enable_compliance": request.policy_config.enable_compliance,
                    "strict_mode": request.policy_config.strict_mode,
                    "log_violations": request.policy_config.log_violations,
                    "enable_audit_logging": request.policy_config.enable_audit_logging,
                    "compliance_level": request.policy_config.compliance_level,
                    "custom_policies": request.policy_config.custom_policies or [],
                }} if request.policy_config else {}),
            },
        )
        
        # Store tools separately
        from .storage import store_agent_tools
        logger.info(f"💾 [create-direct] About to store {len(tools_config)} tools for agent {agent_id}")
        await store_agent_tools(agent_id, tools_config, user_id)
        logger.info(f"✅ [create-direct] Successfully stored tools for agent {agent_id}")
        
        # Validate and store sub-agents separately if any
        if request.sub_agents:
            from .subagent_manager import SubAgentManager
            subagent_manager = SubAgentManager()

            # Validate subagent tools before storing
            available_tool_names = {t.get("name") for t in available_tools}
            for subagent in request.sub_agents:
                subagent_name = subagent.get("name", "unnamed")
                subagent_tools = subagent.get("tools", [])

                # Validate all tools in subagent exist in available tools
                for tool_name in subagent_tools:
                    if not isinstance(tool_name, str):
                        raise HTTPException(
                            status_code=400,
                            detail=f"Invalid tool format in subagent '{subagent_name}': {tool_name}"
                        )
                    if tool_name not in available_tool_names:
                        raise HTTPException(
                            status_code=400,
                            detail=f"Tool '{tool_name}' not found in available tools for subagent '{subagent_name}'"
                        )

                # Validate subagent has required fields
                if not subagent.get("name"):
                    raise HTTPException(
                        status_code=400,
                        detail="Subagent missing required field: name"
                    )
                if not subagent.get("system_prompt"):
                    raise HTTPException(
                        status_code=400,
                        detail=f"Subagent '{subagent_name}' missing required field: system_prompt"
                    )
                if not subagent_tools or len(subagent_tools) == 0:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Subagent '{subagent_name}' must have at least 1 tool"
                    )

            # Validation passed, store subagents
            await subagent_manager.store_subagents(agent_id, request.sub_agents)
        
        # Store user-agent mapping
        from .database import execute_sql
        await execute_sql(
            """
            INSERT INTO user_agent_mappings (user_id, agent_id, is_owner, has_custom_credentials)
            VALUES ($1, $2, $3, $4)
            ON CONFLICT (user_id, agent_id) DO NOTHING
            """,
            user_id,
            agent_id,
            True,  # is_owner
            False,  # has_custom_credentials
        )
        
        # Store connection mappings for agent isolation
        if request.connection_mappings:
            from .agent_connection_manager import AgentConnectionManager
            connection_manager = AgentConnectionManager()
            for mapping in request.connection_mappings:
                await connection_manager.map_agent_connection(
                    agent_id=agent_id,
                    user_id=user_id,
                    mcp_server_name=mapping.mcp_server_name,
                    nango_provider_key=mapping.nango_provider_key,
                    nango_connection_id=mapping.nango_connection_id,
                )
            logger.info(f"Stored {len(request.connection_mappings)} connection mappings for agent {agent_id}")
        
        # Get agent summary
        from .agent_loader import get_agent_summary
        agent_summary = await get_agent_summary(agent_id)
        agent_info = AgentInfo(
            agent_id=agent_summary["agent_id"],
            name=agent_summary["name"],
            description=agent_summary["description"],
            status=agent_summary["status"],
            created_at=agent_summary["created_at"],
            created_by=agent_summary["created_by"],
            is_owner=True,
            is_reused=False,
            tools_count=agent_summary["tools_count"],
            sub_agents_count=agent_summary["sub_agents_count"],
            execution_count=agent_summary["execution_count"],
        )
        
        from .models import AgentCreationState
        return CreateAgentResponse(
            agent_id=agent_id,
            workflow_id="",  # Empty string for direct creation (no workflow)
            state=AgentCreationState.ACTIVE,  # Agent is created and active
            status="active",
            reused_existing=False,
            agent=agent_info,
            message=f"Agent '{request.name}' created successfully with {len(filtered_tools)} tools",
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to create agent directly: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


# ============================================
# Workflow API Endpoints
# ============================================

@app.post("/api/workflows/create", response_model=WorkflowResponse)
async def create_workflow(
    request: CreateWorkflowRequest,
    user_id: str = Depends(get_current_user),
):
    """
    Step 1: User requests agent creation.
    System analyzes request, fetches conversation history from DB,
    asks clarifying questions if needed, and generates plan when ready.
    """
    try:
        result = await workflow.step1_analyze_request(
            user_prompt=request.prompt,
            user_id=user_id,
            session_id=request.session_id,
        )
        return WorkflowResponse(**result)
    except Exception as e:
        logger.error(f"Failed to create workflow: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/workflows/{workflow_id}/plan")
async def get_proposed_plan(workflow_id: str):
    """
    Step 2: Retrieve the proposed plan for user review.
    """
    try:
        result = await workflow.step2_get_plan(workflow_id)
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to get plan: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/workflows/{workflow_id}/modify")
async def modify_plan(
    workflow_id: str,
    modifications: PlanModificationRequest,
    user_id: str = Depends(get_current_user),
):
    """
    Step 3: User requests modifications to the plan (structured).
    """
    try:
        result = await workflow.step3_modify_plan(workflow_id, modifications)
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to modify plan: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/workflows/{workflow_id}/process-comments")
async def process_comments(
    workflow_id: str,
    request: ProcessCommentsRequest,
    user_id: str = Depends(get_current_user),
):
    """
    Process comments on plan elements and regenerate plan using LLM.
    
    Accepts natural language comments on specific plan elements and uses LLM
    to interpret and apply changes to the plan.
    
    Returns:
    - Updated plan
    - Original plan (for diff)
    - Diff showing what changed
    """
    try:
        result = await workflow.process_comments(workflow_id, request.comments)
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to process comments: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/workflows/{workflow_id}/approve")
async def approve_plan(
    workflow_id: str,
    user_id: str = Depends(get_current_user),
):
    """
    Step 4: User approves the plan.
    Returns credential requirements.
    """
    try:
        result = await workflow.step4_approve_plan(workflow_id)
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to approve plan: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/workflows/{workflow_id}/credentials", response_model=CredentialsResponse)
async def provide_credentials(
    workflow_id: str,
    credentials: CredentialsRequest,
    user_id: str = Depends(get_current_user),
):
    """
    Step 5: User provides required credentials.
    """
    try:
        result = await workflow.step5_provide_credentials(
            workflow_id=workflow_id,
            user_id=user_id,
            credentials=credentials,
        )
        return CredentialsResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to provide credentials: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/workflows/{workflow_id}/create-agent", response_model=CreateAgentResponse)
async def create_agent_from_workflow(
    workflow_id: str,
    request: Optional[CreateAgentFromWorkflowRequest] = None,
    user_id: str = Depends(get_current_user),
):
    """
    Step 6: Create the agent after approval and credentials.
    OR reuse existing similar agent with user's credentials.
    """
    try:
        enable_citations = request.enable_citations if request and hasattr(request, 'enable_citations') else False
        has_knowledge_base = request.has_knowledge_base if request and hasattr(request, 'has_knowledge_base') else False
        result = await workflow.step6_create_agent(
            workflow_id=workflow_id,
            user_id=user_id,
            enable_citations=enable_citations,
            has_knowledge_base=has_knowledge_base,
        )

        # If agent was reused, get agent info
        if result.get("reused_existing"):
            agent_summary = await get_agent_summary(result["agent_id"])
            agent_info = AgentInfo(
                agent_id=agent_summary["agent_id"],
                name=agent_summary["name"],
                description=agent_summary["description"],
                status=agent_summary["status"],
                created_at=agent_summary["created_at"],
                created_by=agent_summary["created_by"],
                is_owner=False,
                is_reused=True,
                tools_count=agent_summary["tools_count"],
                sub_agents_count=agent_summary["sub_agents_count"],
                execution_count=agent_summary["execution_count"],
            )
        else:
            # Agent was created, get summary
            agent_summary = await get_agent_summary(result["agent_id"])
            agent_info = AgentInfo(
                agent_id=agent_summary["agent_id"],
                name=agent_summary["name"],
                description=agent_summary["description"],
                status=agent_summary["status"],
                created_at=agent_summary["created_at"],
                created_by=agent_summary["created_by"],
                is_owner=True,
                is_reused=False,
                tools_count=agent_summary["tools_count"],
                sub_agents_count=agent_summary["sub_agents_count"],
                execution_count=agent_summary["execution_count"],
            )

        return CreateAgentResponse(
            agent_id=result.get("agent_id", "pending"),
            workflow_id=workflow_id,
            state=result.get("state", "creation_in_progress"),
            status=result.get("status", "pending"),
            reused_existing=result.get("reused_existing", False),
            original_agent_id=result.get("original_agent_id"),
            agent=agent_info,
            message=result.get("message", "Agent creation initiated"),
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to create agent: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/workflows/{workflow_id}/status")
async def get_workflow_status(workflow_id: str):
    """Get current status of workflow."""
    try:
        result = await workflow.get_workflow_status(workflow_id)
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to get workflow status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/workflows")
async def list_user_workflows(
    user_id: str = Depends(get_current_user),
    status: Optional[str] = None,
):
    """List all workflows for the user."""
    # TODO: Implement workflow listing
    return {"workflows": []}


@app.delete("/api/workflows/{workflow_id}")
async def cancel_workflow(
    workflow_id: str,
    user_id: str = Depends(get_current_user),
):
    """Cancel a workflow (before agent creation)."""
    # TODO: Implement workflow cancellation
    return {"success": True, "message": "Workflow cancelled"}


# ============================================
# Agent Management Endpoints
# ============================================

@app.get("/api/agents")
async def list_user_agents_endpoint(
    user_id: str = Depends(get_current_user),
):
    """
    List all agents available to the user.
    Includes agents created by user and agents reused by user.
    """
    try:
        logger.info(f"🚀 [list_user_agents_endpoint] Starting - user_id: {user_id}")
        agents = await list_user_agents(user_id)
        logger.info(f"📦 [list_user_agents_endpoint] Received {len(agents)} agents from storage layer")
        if agents:
            logger.info(f"📄 [list_user_agents_endpoint] Sample agent data: {agents[0] if agents else 'None'}")
        else:
            logger.warning(f"⚠️ [list_user_agents_endpoint] No agents returned from storage layer for user {user_id}")
        
        # Convert agents to AgentInfo objects
        agent_list = []
        for a in agents:
            try:
                # Parse metadata if it's a string
                metadata = a.get("metadata", {})
                if isinstance(metadata, str):
                    import json
                    try:
                        metadata = json.loads(metadata)
                    except:
                        metadata = {}
                
                agent_info = AgentInfo(
                    agent_id=str(a["agent_id"]),
                    name=str(a["name"]),
                    description=str(a.get("description", "") or ""),
                    status=str(a.get("status", "active") or "active"),
                    created_at=a["created_at"],
                    created_by=str(a["created_by"]),
                    is_owner=bool(a.get("is_owner", False)),
                    is_reused=bool(a.get("is_reused", False)),
                    tools_count=int(a.get("tools_count", 0) or 0),
                    sub_agents_count=int(a.get("sub_agents_count", 0) or 0),
                    execution_count=int(a.get("execution_count", 0) or 0),
                    system_prompt=str(a.get("system_prompt", "") or ""),
                    metadata=metadata,
                )
                agent_list.append(agent_info)
            except Exception as e:
                logger.error(f"Failed to create AgentInfo for agent {a.get('agent_id')}: {e}", exc_info=True)
                logger.error(f"Agent data: {a}")
        
        result = {"agents": agent_list}
        logger.info(f"Returning {len(result['agents'])} agents in response")
        response_structure = [{"id": a.agent_id, "name": a.name} for a in result["agents"]]
        logger.info(f"Response structure: {response_structure}")

        # Store response structure in MLflow for audit/debugging
        try:
            from services.shared.mlflow_config import is_mlflow_enabled
            from services.shared.mlflow_utils import safe_log_text, sanitize_text_for_mlflow
            import mlflow

            if is_mlflow_enabled():
                response_payload = {
                    "event": "list_user_agents_response",
                    "user_id": user_id,
                    "agents_count": len(result["agents"]),
                    "response_structure": response_structure,
                }
                response_json = json.dumps(response_payload, indent=2, default=str, ensure_ascii=True)
                with mlflow.start_run(run_name="list_user_agents_response", nested=True):
                    safe_log_text(mlflow, response_json, "list_user_agents_response.json")
                    # MLflow tag limit is 5000 characters, trim if needed
                    if len(response_json) > 5000:
                        # Reserve space for truncation message
                        truncation_msg = f"\n\n... (truncated, original length: {len(response_json)} chars)"
                        max_content_length = 5000 - len(truncation_msg)
                        tag_content = response_json[:max_content_length] + truncation_msg
                    else:
                        tag_content = response_json
                    mlflow.set_tag("mlflow.note.content", tag_content)
        except Exception as e:
            try:
                from services.shared.mlflow_utils import sanitize_text_for_mlflow
                logger.warning(
                    "Failed to log list_user_agents response payload to MLflow: %s",
                    sanitize_text_for_mlflow(str(e)),
                )
            except Exception:
                logger.warning("Failed to log list_user_agents response payload to MLflow: %s", str(e))

        return result
    except Exception as e:
        logger.error(f"Failed to list agents: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/agents/{agent_id}")
async def get_agent_details(agent_id: str, user_id: str = Depends(get_current_user)):
    """Get full details of an agent."""
    try:
        agent = await load_agent_from_db(agent_id, user_id)
        return agent
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to get agent: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/agents/{agent_id}/execute", response_model=AgentExecutionResult)
async def execute_agent(
    agent_id: str,
    request: ExecuteAgentRequest,
    user_id: str = Depends(get_current_user),
):
    """
    Execute a task with a specific dynamic agent.
    Uses user's specific credentials if available.
    Supports using stale data from knowledge base when use_stale_data=True.
    """
    logger.info(f"🚀 [Execute Agent] Agent ID: {agent_id}, User ID: {user_id}")
    logger.info(f"   📋 Task: {request.task}")
    logger.info(f"   📊 Use Stale Data: {request.use_stale_data}")
    
    trace_id = str(uuid4())
    start_time = datetime.utcnow()

    try:
        # Load agent with user context
        logger.info(f"   📥 Loading agent from DB for user: {user_id}")
        agent_config = await load_agent_from_db(agent_id, user_id)

        # Handle stale data mode
        query = request.task
        if request.use_stale_data:
            try:
                from .knowledge_context import fetch_agent_activities, format_activities_as_context
                from .agent_source_mapper import get_agent_sources
                
                logger.info(f"   📚 Fetching stale data for agent {agent_id}")
                
                # Fetch agent-specific activities
                activities = await fetch_agent_activities(
                    user_id=user_id,
                    agent_id=agent_id,
                    hours=24,
                    force_refresh=False
                )
                
                # Get agent sources and name for context formatting
                sources = await get_agent_sources(agent_id, user_id)
                agent_name = agent_config.get("name", "Agent")
                
                # Format activities as context
                if activities:
                    formatted_context = format_activities_as_context(
                        activities=activities,
                        agent_name=agent_name,
                        sources=sources
                    )
                    
                    # Prepend context to query
                    query = f"""Context from last 24 hours for {agent_name} ({', '.join(sources) if sources else 'all sources'}):

{formatted_context}

User Query: {request.task}"""
                    
                    logger.info(f"   ✓ Added {len(activities)} activities as context")
                else:
                    logger.info(f"   ⚠ No activities found for agent {agent_id}")
                    query = f"""No recent activities found for {agent_name} in the last 24 hours.

User Query: {request.task}"""
                
            except Exception as e:
                error_msg = str(e)
                logger.warning(f"   ⚠ Failed to fetch stale data, falling back to realtime: {error_msg}")
                
                # Check if it's a service unavailable error
                if "unavailable" in error_msg.lower() or "connection" in error_msg.lower():
                    logger.error(f"   ❌ Daily briefing service is unavailable. Using realtime data instead.")
                else:
                    logger.error(f"   ❌ Error fetching stale data: {error_msg}. Using realtime data instead.")
                
                # Fallback to normal execution with realtime data
                if request.context:
                    import json
                    context_str = json.dumps(request.context, indent=2)
                    query = f"{request.task}\n\nContext: {context_str}"
        else:
            # Normal mode - use provided context if available
            if request.context:
                import json
                context_str = json.dumps(request.context, indent=2)
                query = f"{request.task}\n\nContext: {context_str}"

        # Recreate Deep Agent instance
        from .factory import DeepAgentFactory
        factory = DeepAgentFactory()
        creation_result = await factory.create_agent(agent_config, user_id)
        deep_agent = creation_result["deep_agent"]

        # Deep Agents use LangGraph format: {"messages": [{"role": "user", "content": query}]}
        agent_result = await deep_agent.ainvoke({
            "messages": [{"role": "user", "content": query}]
        })

        # Extract response from agent result
        # Deep Agents return dict with "messages" list
        if isinstance(agent_result, dict):
            messages = agent_result.get("messages", [])
            if messages:
                last_message = messages[-1]
                if isinstance(last_message, dict):
                    result = last_message.get("content", "")
                else:
                    result = getattr(last_message, "content", "")
            else:
                result = str(agent_result)
        else:
            result = str(agent_result)

        execution_time = (datetime.utcnow() - start_time).total_seconds() * 1000

        # Update last used
        await update_agent_last_used(agent_id)

        return AgentExecutionResult(
            agent_id=agent_id,
            task=request.task,
            success=True,
            result=result,
            tools_used=[],  # TODO: Extract from Deep Agent response
            execution_time_ms=execution_time,
            trace_id=trace_id,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Agent execution failed: {e}")
        execution_time = (datetime.utcnow() - start_time).total_seconds() * 1000
        return AgentExecutionResult(
            agent_id=agent_id,
            task=request.task,
            success=False,
            error=str(e),
            tools_used=[],
            execution_time_ms=execution_time,
            trace_id=trace_id,
        )


@app.post("/api/agents/{agent_id}/pause")
async def pause_agent(agent_id: str):
    """Pause agent (stop accepting new tasks)."""
    from .storage import update_agent_status
    try:
        await update_agent_status(agent_id, "paused")
        return {"success": True, "message": f"Agent {agent_id} paused"}
    except Exception as e:
        logger.error(f"Failed to pause agent: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.put("/api/agents/{agent_id}", response_model=CreateAgentResponse)
async def update_agent(
    agent_id: str,
    request: CreateDirectAgentRequest,
    user_id: str = Depends(get_current_user),
):
    """
    Update an existing agent's configuration.
    Updates name, description, system_prompt, LLM config, tools, sub-agents, and connection mappings.
    """
    try:
        from .factory import DeepAgentFactory
        from .tool_manager import ToolManager
        from .tool_selector import filter_tools_by_selection, validate_selected_tools
        from .storage import store_agent, store_agent_tools
        from .database import execute_sql, fetch_one
        from .models import TrustLevel, AgentCapability
        
        # Verify agent exists and user owns it
        agent = await fetch_one(
            """
            SELECT da.agent_id, da.created_by, da.status
            FROM dynamic_agents da
            LEFT JOIN user_agent_mappings uam ON da.agent_id = uam.agent_id AND uam.user_id = $2
            WHERE da.agent_id = $1
            AND COALESCE(da.status, 'active') != 'deleted'
            AND (da.created_by = $2 OR uam.is_owner = true)
            """,
            agent_id,
            user_id,
        )
        
        if not agent:
            raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found or access denied")
        
        factory = DeepAgentFactory()
        tool_manager = ToolManager()
        
        # Get all available tools
        available_tools = await tool_manager.get_available_tools()
        
        # Validate selected tools
        validation = validate_selected_tools(request.selected_tools, available_tools)
        if not validation["valid"]:
            invalid_msg = f"Invalid tools: {validation['invalid_tools']}"
            if validation["missing_servers"]:
                invalid_msg += f" Missing servers: {validation['missing_servers']}"
            raise HTTPException(status_code=400, detail=invalid_msg)
        
        # Filter tools based on selection
        filtered_tools = await filter_tools_by_selection(available_tools, request.selected_tools)
        
        # Convert filtered tools to the format expected by factory
        tools_config = []
        for tool in filtered_tools:
            tools_config.append({
                "name": tool.get("name"),
                "type": tool.get("type", "mcp"),
                "server": tool.get("server") or tool.get("serverName"),
                "description": tool.get("description"),
            })
        
        # Add custom tools
        for custom_tool in request.custom_tools or []:
            tools_config.append({
                "name": custom_tool,
                "type": "custom",
            })
        
        # Extract LLM config
        llm_config = request.llm_config
        llm_provider = llm_config.get("provider", "openrouter")
        llm_model = llm_config.get("model", llm_settings.get("model", "anthropic/claude-sonnet-4"))
        llm_temperature = llm_config.get("temperature", 0.7)
        llm_max_tokens = llm_config.get("max_tokens", 4096)
        
        # Extract memory config
        memory_config = request.memory or {}
        enable_memory = memory_config.get("enable_memory", False)
        memory_backend_type = memory_config.get("backend_type")
        
        # Prepare policy config for JSON storage
        policy_config_json = None
        if request.policy_config:
            policy_config_json = {
                "enable_compliance": request.policy_config.enable_compliance,
                "strict_mode": request.policy_config.strict_mode,
                "log_violations": request.policy_config.log_violations,
                "enable_audit_logging": request.policy_config.enable_audit_logging,
                "compliance_level": request.policy_config.compliance_level,
                "custom_policies": request.policy_config.custom_policies or [],
            }

        # Update agent in database with ALL metadata fields
        await execute_sql(
            """
            UPDATE dynamic_agents
            SET name = $1,
                description = $2,
                system_prompt = $3,
                llm_provider = $4,
                llm_model = $5,
                llm_temperature = $6,
                llm_max_tokens = $7,
                enable_memory = $8,
                memory_backend_type = $9,
                metadata = jsonb_set(
                    jsonb_set(
                        jsonb_set(
                            jsonb_set(
                                jsonb_set(
                                    jsonb_set(
                                        jsonb_set(
                                            jsonb_set(
                                                jsonb_set(
                                                    jsonb_set(
                                                        jsonb_set(
                                                            jsonb_set(
                                                                jsonb_set(
                                                                    jsonb_set(
                                                                        COALESCE(metadata, '{}'::jsonb),
                                                                        '{tools_count}',
                                                                        to_jsonb($10::int)
                                                                    ),
                                                                    '{sub_agents_count}',
                                                                    to_jsonb($11::int)
                                                                ),
                                                                '{input_placeholder}',
                                                                CASE WHEN $13::text = '' THEN 'null'::jsonb ELSE to_jsonb($13::text) END
                                                            ),
                                                            '{conversation_starter}',
                                                            CASE WHEN $14::text = '' THEN 'null'::jsonb ELSE to_jsonb($14::text) END
                                                        ),
                                                        '{allow_file_uploads}',
                                                        to_jsonb($15::boolean)
                                                    ),
                                                    '{allowed_file_types}',
                                                    to_jsonb($16::text[])
                                                ),
                                                '{enable_citations}',
                                                to_jsonb($17::boolean)
                                            ),
                                            '{enable_hil}',
                                            to_jsonb($18::boolean)
                                        ),
                                        '{critical_tools}',
                                        to_jsonb($19::text[])
                                    ),
                                    '{hil_timeout_seconds}',
                                    to_jsonb($20::int)
                                ),
                                '{hil_approval_mode}',
                                to_jsonb($21::text)
                            ),
                            '{hil_custom_rules}',
                            to_jsonb($22::jsonb)
                        ),
                        '{hil_smart_approval_enabled}',
                        to_jsonb($23::boolean)
                    ),
                    '{hil_smart_approval_confidence_threshold}',
                    to_jsonb($24::float)
                )
            WHERE agent_id = $12
            """,
            request.name,
            request.description,
            request.system_prompt,
            llm_provider,
            llm_model,
            llm_temperature,
            llm_max_tokens,
            enable_memory,
            memory_backend_type,
            len(tools_config),
            len(request.sub_agents or []),
            agent_id,
            request.input_placeholder or "",
            request.conversation_starter or "",
            request.allow_file_uploads or False,
            request.allowed_file_types or [],
            request.enable_citations or False,
            request.enable_hil or False,
            request.critical_tools or [],
            request.hil_timeout_seconds or 300,
            request.hil_approval_mode or "smart",
            json.dumps(request.hil_custom_rules or []),
            request.hil_smart_approval_enabled or False,
            request.hil_smart_approval_confidence_threshold or 0.8,
        )

        # Update policy config separately if provided
        if policy_config_json:
            await execute_sql(
                """
                UPDATE dynamic_agents
                SET metadata = jsonb_set(
                    COALESCE(metadata, '{}'::jsonb),
                    '{policy_config}',
                    to_jsonb($1::jsonb)
                )
                WHERE agent_id = $2
                """,
                json.dumps(policy_config_json),
                agent_id,
            )

        
        # Delete old tools
        await execute_sql(
            "DELETE FROM agent_tools WHERE agent_id = $1",
            agent_id,
        )
        await execute_sql(
            "DELETE FROM agent_tool_usage WHERE agent_id = $1",
            agent_id,
        )
        
        # Store new tools
        await store_agent_tools(agent_id, tools_config, user_id)
        
        # Validate and update sub-agents
        if request.sub_agents:
            from .subagent_manager import SubAgentManager
            subagent_manager = SubAgentManager()

            # Validate subagent tools before storing
            available_tool_names = {t.get("name") for t in available_tools}
            for subagent in request.sub_agents:
                subagent_name = subagent.get("name", "unnamed")
                subagent_tools = subagent.get("tools", [])

                # Validate all tools in subagent exist in available tools
                for tool_name in subagent_tools:
                    if not isinstance(tool_name, str):
                        raise HTTPException(
                            status_code=400,
                            detail=f"Invalid tool format in subagent '{subagent_name}': {tool_name}"
                        )
                    if tool_name not in available_tool_names:
                        raise HTTPException(
                            status_code=400,
                            detail=f"Tool '{tool_name}' not found in available tools for subagent '{subagent_name}'"
                        )

                # Validate subagent has required fields
                if not subagent.get("name"):
                    raise HTTPException(
                        status_code=400,
                        detail="Subagent missing required field: name"
                    )
                if not subagent.get("system_prompt"):
                    raise HTTPException(
                        status_code=400,
                        detail=f"Subagent '{subagent_name}' missing required field: system_prompt"
                    )
                if not subagent_tools or len(subagent_tools) == 0:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Subagent '{subagent_name}' must have at least 1 tool"
                    )

            # Delete old sub-agents
            await execute_sql(
                "DELETE FROM agent_subagents WHERE agent_id = $1",
                agent_id,
            )
            # Store new sub-agents
            await subagent_manager.store_subagents(agent_id, request.sub_agents)
        
        # Update connection mappings
        if request.connection_mappings is not None:
            from .agent_connection_manager import AgentConnectionManager
            connection_manager = AgentConnectionManager()
            # Delete old mappings
            await execute_sql(
                "DELETE FROM agent_connections WHERE agent_id = $1",
                agent_id,
            )
            # Store new mappings
            for mapping in request.connection_mappings:
                await connection_manager.map_agent_connection(
                    agent_id=agent_id,
                    user_id=user_id,
                    mcp_server_name=mapping.mcp_server_name,
                    nango_provider_key=mapping.nango_provider_key,
                    nango_connection_id=mapping.nango_connection_id,
                )
            logger.info(f"Updated {len(request.connection_mappings)} connection mappings for agent {agent_id}")
        
        # Get updated agent summary
        from .agent_loader import get_agent_summary
        agent_summary = await get_agent_summary(agent_id)
        agent_info = AgentInfo(
            agent_id=agent_summary["agent_id"],
            name=agent_summary["name"],
            description=agent_summary["description"],
            status=agent_summary["status"],
            created_at=agent_summary["created_at"],
            created_by=agent_summary["created_by"],
            is_owner=True,
            is_reused=False,
            tools_count=agent_summary["tools_count"],
            sub_agents_count=agent_summary["sub_agents_count"],
            execution_count=agent_summary["execution_count"],
        )
        
        from .models import AgentCreationState
        
        # Evict agent cache after successful update
        try:
            from services.websocket.src.utils.agent_cache import evict_agent_cache
            deleted_count = await evict_agent_cache(agent_id)
            logger.info(f"Evicted {deleted_count} Redis cache entries after agent update for {agent_id}")
            # Note: evict_agent_cache also publishes a Redis pub/sub event to invalidate
            # in-memory cache in the websocket service
        except Exception as e:
            logger.warning(f"Failed to evict agent cache: {e}")
        
        return CreateAgentResponse(
            agent_id=agent_id,
            workflow_id="",
            state=AgentCreationState.ACTIVE,
            status="active",
            reused_existing=False,
            agent=agent_info,
            message=f"Agent '{request.name}' updated successfully with {len(filtered_tools)} tools",
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update agent: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/agents/{agent_id}")
async def delete_agent(
    agent_id: str,
    user_id: str = Depends(get_current_user),
):
    """Delete agent and cleanup resources."""
    from .storage import update_agent_status
    from .database import fetch_one
    
    # Verify agent exists and user owns it
    agent = await fetch_one(
        """
        SELECT da.agent_id, da.created_by, da.status
        FROM dynamic_agents da
        LEFT JOIN user_agent_mappings uam ON da.agent_id = uam.agent_id AND uam.user_id = $2
        WHERE da.agent_id = $1
        AND COALESCE(da.status, 'active') != 'deleted'
        AND (da.created_by = $2 OR uam.is_owner = true)
        """,
        agent_id,
        user_id,
    )
    
    if not agent:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found or access denied")
    
    try:
        await update_agent_status(agent_id, "deleted")
        return {"success": True, "message": f"Agent {agent_id} deleted"}
    except Exception as e:
        logger.error(f"Failed to delete agent: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================
# Startup/shutdown
# ============================================

@app.on_event("startup")
async def startup():
    """Initialize service on startup."""
    # Ensure default agents exist
    try:
        from .default_agents import ensure_default_agents_exist
        await ensure_default_agents_exist()
        logger.info("✅ Default agents initialized")
    except Exception as e:
        logger.warning(f"Failed to initialize default agents: {e}")
    logger.info("Agent Factory starting up...")
    # Initialize database schema
    await init_schema()
    
    # Ensure default agents exist (after schema is initialized)
    try:
        from .default_agents import ensure_default_agents_exist
        await ensure_default_agents_exist()
        logger.info("✅ Default agents initialized")
    except Exception as e:
        logger.warning(f"Failed to initialize default agents: {e}")
    
    # Initialize knowledge fetch tracking table
    try:
        from .knowledge_fetch_tracker import init_fetch_tracking_table
        await init_fetch_tracking_table()
    except Exception as e:
        logger.warning(f"Failed to initialize fetch tracking table: {e}")
    
    # Initialize Phoenix tracing
    try:
        from services.shared.tracing.phoenix_tracer import init_phoenix_tracing, init_phoenix_logging
        if init_phoenix_tracing():
            # Initialize logging after tracing (logging requires tracing to be initialized)
            init_phoenix_logging()
    except ImportError:
        logger.info("Phoenix tracing not available (packages not installed)")
    except Exception as e:
        logger.warning(f"Failed to initialize Phoenix tracing: {e}")

    # Initialize MLflow tracking
    logger.info("📊 [MLflow] Starting MLflow initialization...")
    try:
        from services.shared.mlflow_config import init_mlflow, is_mlflow_enabled
        import os
        
        # Log environment variables before initialization
        mlflow_enabled_env = os.getenv("MLFLOW_ENABLED", "not set")
        mlflow_uri_env = os.getenv("MLFLOW_TRACKING_URI", "not set")
        mlflow_exp_env = os.getenv("MLFLOW_EXPERIMENT_NAME", "not set")
        logger.info(f"📊 [MLflow] Environment variables - ENABLED: {mlflow_enabled_env}, URI: {mlflow_uri_env}, EXPERIMENT: {mlflow_exp_env}")
        
        result = init_mlflow()
        if result:
            logger.info("📊 ✅ MLflow tracking initialized successfully")
        else:
            logger.warning(f"📊 ⚠️ MLflow initialization returned False. MLFLOW_ENABLED={mlflow_enabled_env}")
            logger.warning(f"📊 ⚠️ To enable MLflow, set MLFLOW_ENABLED=true in your .env file")
        
        # Verify it's actually enabled
        if is_mlflow_enabled():
            logger.info("📊 ✅ MLflow is enabled and ready for tracking")
        else:
            logger.warning(f"📊 ⚠️ MLflow is NOT enabled. Check MLFLOW_ENABLED environment variable (current: {mlflow_enabled_env})")
    except ImportError as e:
        logger.warning(f"📊 ⚠️ MLflow not available (packages not installed): {e}")
        logger.warning(f"📊 ⚠️ Install MLflow with: pip install mlflow>=2.10.0")
    except Exception as e:
        logger.error(f"📊 ❌ Failed to initialize MLflow: {e}", exc_info=True)


@app.on_event("shutdown")
async def shutdown():
    global http_client
# Agent Connection Management (for MCP OAuth isolation)
class AgentConnectionRequest(BaseModel):
    """Request to map an agent to a Nango connection."""
    mcp_server_name: str = Field(..., description="MCP server name (e.g., 'gmail-mcp')")
    nango_provider_key: str = Field(..., description="Nango provider key (e.g., 'google-mail')")
    nango_connection_id: str = Field(..., description="Nango connection ID to use")


@app.post("/api/agents/{agent_id}/connections")
async def map_agent_connection(
    agent_id: str,
    request: AgentConnectionRequest,
    user_id: str = Depends(get_current_user),
):
    """Map an agent to a specific Nango connection for MCP OAuth isolation."""
    try:
        from .agent_connection_manager import AgentConnectionManager
        
        # Verify agent exists and user has access
        agent = await load_agent_from_db(agent_id, user_id)
        if not agent:
            raise HTTPException(status_code=404, detail="Agent not found")
        
        connection_manager = AgentConnectionManager()
        success = await connection_manager.map_agent_connection(
            agent_id=agent_id,
            user_id=user_id,
            mcp_server_name=request.mcp_server_name,
            nango_provider_key=request.nango_provider_key,
            nango_connection_id=request.nango_connection_id,
        )
        
        if not success:
            raise HTTPException(status_code=500, detail="Failed to map agent connection")
        
        return {
            "success": True,
            "message": f"Agent {agent_id} mapped to connection {request.nango_connection_id} for {request.mcp_server_name}",
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to map agent connection: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/agents/{agent_id}/connections")
async def get_agent_connections(
    agent_id: str,
    user_id: str = Depends(get_current_user),
):
    """Get all connection mappings for an agent."""
    try:
        from .agent_connection_manager import AgentConnectionManager
        
        # Verify agent exists and user has access
        agent = await load_agent_from_db(agent_id, user_id)
        if not agent:
            raise HTTPException(status_code=404, detail="Agent not found")
        
        connection_manager = AgentConnectionManager()
        connections = await connection_manager.list_agent_connections(agent_id, user_id)
        
        return {
            "agent_id": agent_id,
            "connections": connections,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get agent connections: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/agents/{agent_id}/connections/{mcp_server_name}")
async def remove_agent_connection(
    agent_id: str,
    mcp_server_name: str,
    user_id: str = Depends(get_current_user),
):
    """Remove a connection mapping for an agent."""
    try:
        from .agent_connection_manager import AgentConnectionManager
        
        # Verify agent exists and user has access
        agent = await load_agent_from_db(agent_id, user_id)
        if not agent:
            raise HTTPException(status_code=404, detail="Agent not found")
        
        connection_manager = AgentConnectionManager()
        success = await connection_manager.remove_agent_connection(
            agent_id=agent_id,
            user_id=user_id,
            mcp_server_name=mcp_server_name,
        )
        
        if not success:
            raise HTTPException(status_code=500, detail="Failed to remove agent connection")
        
        return {
            "success": True,
            "message": f"Connection mapping removed for agent {agent_id}, server {mcp_server_name}",
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to remove agent connection: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/claims/seed")
async def seed_claims_endpoint(
    count: int = Query(default=20, ge=1, le=100, description="Number of claims to seed"),
    clear_existing: bool = Query(default=True, description="Clear existing seeded claims first"),
    user_id: str = Depends(get_current_user),
):
    """Seed the database with randomized insurance claims for testing."""
    try:
        from .seed_claims import seed_claims
        
        result = await seed_claims(count=count, clear_existing=clear_existing)
        return {
            "success": True,
            "message": f"Seeded {result['inserted']} claims successfully",
            **result
        }
    except Exception as e:
        logger.error(f"Failed to seed claims: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/claims/seed")
async def clear_seeded_claims_endpoint(
    user_id: str = Depends(get_current_user),
):
    """Clear all seeded claims from the database."""
    try:
        from .seed_claims import clear_claims, _get_connection, _release_connection
        
        conn = await _get_connection()
        try:
            deleted_count = await clear_claims(conn)
            return {
                "success": True,
                "message": f"Cleared {deleted_count} seeded claims",
                "deleted": deleted_count
            }
        finally:
            await _release_connection(conn)
    except Exception as e:
        logger.error(f"Failed to clear seeded claims: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/claims/seed/stats")
async def get_seeded_claims_stats(
    user_id: str = Depends(get_current_user),
):
    """Get statistics about seeded claims."""
    try:
        from .seed_claims import _get_connection, _release_connection
        
        conn = await _get_connection()
        try:
            # Count seeded claims
            seeded_count = await conn.fetchval(
                "SELECT COUNT(*) FROM insurance_claims WHERE metadata->>'source' = 'seeded'"
            )
            
            # Count by status
            status_counts = await conn.fetch("""
                SELECT status, COUNT(*) as count
                FROM insurance_claims
                WHERE metadata->>'source' = 'seeded'
                GROUP BY status
            """)
            
            # Total claim amount
            total_amount = await conn.fetchval("""
                SELECT COALESCE(SUM(claim_amount), 0)
                FROM insurance_claims
                WHERE metadata->>'source' = 'seeded'
            """)
            
            return {
                "status": "success",
                "total_seeded": seeded_count or 0,
                "total_amount": float(total_amount) if total_amount is not None else 0.0,
                "by_status": {row["status"]: row["count"] for row in status_counts}
            }
        finally:
            await _release_connection(conn)
    except Exception as e:
        logger.error(f"Failed to get seeded claims stats: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    # Shutdown Phoenix logging and tracing
    try:
        from services.shared.tracing.phoenix_tracer import shutdown_logging, shutdown_tracing
        shutdown_logging()
        shutdown_tracing()
    except Exception:
        pass
    
    if http_client:
        await http_client.aclose()
    await workflow.close()
    await close_db_pool()
    logger.info("Agent Factory shut down")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 8007)))
