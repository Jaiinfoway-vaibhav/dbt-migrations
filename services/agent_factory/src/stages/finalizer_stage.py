"""Finalizer stage - assembles final agent plan from all stage outputs."""

import logging
from typing import Dict, Any, List

from .state import PlanState

logger = logging.getLogger(__name__)


async def finalizer_stage(state: PlanState) -> PlanState:
    """
    Finalizer stage - assembles final AgentPlan from all stage outputs.

    Args:
        state: Current workflow state

    Returns:
        Updated state with final_plan
    """
    logger.info("[FinalizerStage] Starting final plan assembly...")

    # Import here to avoid circular imports
    from ..models import AgentPlan, ToolInfo, SubAgentInfo, AgentCapability, TrustLevel

    planning_output = state.get("planning_output", {})
    tools_output = state.get("tools_output", {})
    subagents_output = state.get("subagents_output", {})

    # Extract data
    agent_name = planning_output.get("agent_name", "Dynamic Agent")
    agent_description = planning_output.get("agent_description", "")
    needs_hil = planning_output.get("needs_hil", False)

    suggested_tools = tools_output.get("suggested_tools", [])
    suggested_subagents = subagents_output.get("suggested_subagents", [])

    logger.info(f"[FinalizerStage] Assembling plan for '{agent_name}'")
    logger.info(f"[FinalizerStage]   Tools: {len(suggested_tools)}")
    logger.info(f"[FinalizerStage]   Sub-agents: {len(suggested_subagents)}")

    # Convert tools to ToolInfo objects
    tools: List[ToolInfo] = []
    for tool in suggested_tools:
        tools.append(ToolInfo(
            name=tool.get("name", ""),
            description=tool.get("justification", ""),
            type=tool.get("type", "custom"),
            server=tool.get("server"),
            justification=tool.get("justification", ""),
        ))

    # Convert subagents to SubAgentInfo objects
    sub_agents: List[SubAgentInfo] = []
    for sa in suggested_subagents:
        sub_agents.append(SubAgentInfo(
            name=sa.get("name", ""),
            description=sa.get("description", ""),
            system_prompt=sa.get("system_prompt", ""),
            tools=sa.get("tools", []),
            justification=sa.get("justification", ""),
        ))

    # Generate comprehensive system prompt using the system prompt generator
    from ..system_prompt_generator import generate_system_prompt
    
    # Get available tools from state for tool descriptions
    available_tools = state.get("available_tools", [])
    
    # Convert tools to dict format for system prompt generator
    tools_dict = []
    for tool in tools:
        tools_dict.append({
            "name": tool.name,
            "description": tool.description,
            "type": tool.type,
            "server": tool.server,
        })
    
    # Convert subagents to dict format
    subagents_dict = []
    for sa in sub_agents:
        subagents_dict.append({
            "name": sa.name,
            "description": sa.description,
            "system_prompt": sa.system_prompt,
            "tools": sa.tools,
        })
    
        # Configure HIL
    critical_tools = []
    if needs_hil:
        # Mark communication and write tools as critical
        for tool in tools:
            tool_name_lower = tool.name.lower()
            if any(word in tool_name_lower for word in ["send", "email", "delete", "update", "execute", "process"]):
                critical_tools.append(tool.name)
    
    # Generate comprehensive system prompt
    system_prompt = generate_system_prompt(
        agent_name=agent_name,
        agent_description=agent_description,
        domain=planning_output.get("domain", "general"),
        primary_operations=planning_output.get("primary_operations", []),
        workflow_steps=planning_output.get("workflow_steps", []),
        tools=tools_dict,
        sub_agents=subagents_dict if subagents_dict else None,
        needs_hil=needs_hil,
        critical_tools=critical_tools,
        available_tools=available_tools,
    )

    # Determine capabilities (simple heuristic based on operations)
    capabilities = [AgentCapability.READ, AgentCapability.ANALYZE]
    operations_str = " ".join(planning_output.get("primary_operations", [])).lower()

    if any(word in operations_str for word in ["write", "create", "update", "process"]):
        capabilities.append(AgentCapability.WRITE)
    if any(word in operations_str for word in ["send", "notify", "email", "message"]):
        capabilities.append(AgentCapability.COMMUNICATE)
    if any(word in operations_str for word in ["execute", "run", "process"]):
        capabilities.append(AgentCapability.EXECUTE)
    if any(word in operations_str for word in ["generate", "create", "draft"]):
        capabilities.append(AgentCapability.GENERATE)

    # Determine trust level (based on capabilities and HIL needs)
    if needs_hil or AgentCapability.WRITE in capabilities:
        trust_level = TrustLevel.VERIFIED
    else:
        trust_level = TrustLevel.BASIC



    logger.info(f"[FinalizerStage] Capabilities: {[c.value for c in capabilities]}")
    logger.info(f"[FinalizerStage] Trust level: {trust_level.value}")
    logger.info(f"[FinalizerStage] HIL enabled: {needs_hil}")
    logger.info(f"[FinalizerStage] Critical tools: {critical_tools}")

    # Create AgentPlan
    plan = AgentPlan(
        name=agent_name,
        description=agent_description,
        system_prompt=system_prompt,
        tools=tools,
        sub_agents=sub_agents,
        capabilities=capabilities,
        trust_level=trust_level,
        estimated_credentials=[],  # TODO: Infer from MCP tools
        enable_hil=needs_hil,
        critical_tools=critical_tools,
        hil_timeout_seconds=300,
        hil_approval_mode="smart",
        hil_custom_rules=[],
        hil_smart_approval_enabled=True,
        hil_smart_approval_confidence_threshold=0.8,
    )

    state["final_plan"] = plan
    logger.info("[FinalizerStage] Final plan assembled successfully")

    return state
