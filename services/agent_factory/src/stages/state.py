"""State model for multi-stage agent plan generation workflow."""

from typing import TypedDict, Optional, List, Dict, Any
from typing_extensions import NotRequired


class PlanState(TypedDict):
    """
    State managed by LangGraph across all stages.

    This state is passed through the multi-stage workflow:
    Planning → Tools Suggestor → Subagent Suggestor → Finalizer
    """

    # ===== Inputs (set at start) =====
    user_prompt: str
    """The user's request for creating an agent."""

    conversation_history: NotRequired[Optional[List[Dict[str, str]]]]
    """Previous conversation messages for context."""

    available_tools: List[Dict[str, Any]]
    """All available tools from ToolManager (MCP, custom, filesystem)."""

    llm: Any  # BaseChatModel, but using Any to avoid import issues
    """LLM instance for invoking at each stage."""

    user_id: NotRequired[Optional[str]]
    """User ID for loading generated tools."""

    # ===== Stage Outputs =====
    planning_output: NotRequired[Optional[Dict[str, Any]]]
    """
    Output from Planning Stage.

    Format:
    {
        "agent_name": str,
        "agent_description": str,
        "domain": str,  # e.g., "email", "github", "insurance"
        "primary_operations": List[str],  # e.g., ["verify_policy", "process_claim"]
        "workflow_steps": List[str],  # e.g., ["validate", "execute", "notify"]
        "needs_hil": bool,
        "requires_clarification": bool,
        "clarification_questions": List[str]
    }
    """

    tools_output: NotRequired[Optional[Dict[str, Any]]]
    """
    Output from Tools Suggestor Stage.

    Format:
    {
        "suggested_tools": [
            {
                "name": str,
                "server": Optional[str],
                "type": str,  # "mcp", "custom", "filesystem"
                "justification": str,
                "operation": str  # which operation from planning this supports
            }
        ],
        "tool_groups": Dict[str, List[str]],  # e.g., {"email": ["send_email", "list_messages"]}
        "tool_count": int
    }
    """

    subagents_output: NotRequired[Optional[Dict[str, Any]]]
    """
    Output from Subagent Suggestor Stage.

    Format:
    {
        "suggested_subagents": [
            {
                "name": str,
                "description": str,
                "system_prompt": str,
                "tools": List[str],
                "domain": str,
                "justification": str
            }
        ],
        "deduplication_log": List[str]  # Log of deduplication decisions
    }
    """

    final_plan: NotRequired[Optional[Any]]
    """Final AgentPlan object (from models.AgentPlan)."""

    # ===== Control Flow =====
    requires_clarification: NotRequired[bool]
    """If True, workflow stops and returns clarification questions."""

    clarification_questions: NotRequired[List[str]]
    """Questions to ask user if clarification needed."""

    error: NotRequired[Optional[str]]
    """Error message if any stage fails."""
