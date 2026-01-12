"""Subagent Suggestor stage - suggests subagents based on tools output."""

import json
import logging
import re
from typing import Dict, Any

from langchain_core.messages import SystemMessage, HumanMessage
from .state import PlanState

logger = logging.getLogger(__name__)


def build_subagent_suggestion_prompt(
    tools_output: Dict[str, Any],
    planning_output: Dict[str, Any]
) -> str:
    """Build prompt for subagent suggestion."""

    suggested_tools = tools_output.get("suggested_tools", [])
    tool_groups = tools_output.get("tool_groups", {})

    # Format tools
    tools_list = []
    for tool in suggested_tools:
        tools_list.append(f"  - {tool.get('name')}: {tool.get('justification', 'N/A')}")

    tools_str = "\n".join(tools_list) if tools_list else "  (no tools suggested)"

    # Format tool groups
    groups_str = json.dumps(tool_groups, indent=2) if tool_groups else "{}"

    prompt = f"""Based on the tools suggested, determine if subagents are needed.

Planning Context:
- Domain: {planning_output.get('domain')}
- Operations: {planning_output.get('primary_operations')}
- Workflow: {planning_output.get('workflow_steps')}

Suggested Tools ({len(suggested_tools)} total):
{tools_str}

Tool Groups:
{groups_str}

CREATE SUB-AGENTS ONLY IF:
1. Agent has 3+ tools that form a cohesive workflow
2. Tools are grouped by clear domains (email, github, database, etc.)
3. Specialized expertise is needed (SQL generation, code analysis, etc.)
4. Multi-stage workflows exist (validate → execute → analyze)

DO NOT create sub-agents if:
- Agent has fewer than 3 tools total
- Tools don't form clear workflows
- Single-purpose agent (just 1-2 related operations)

If creating sub-agents:
- Each sub-agent should have 1-5 tools
- Sub-agents should have focused, specific purposes
- Provide clear system prompts (2-3 sentences)

Respond ONLY with JSON:
{{
    "suggested_subagents": [
        {{
            "name": "subagent-name",
            "description": "what it does",
            "system_prompt": "2-3 sentence prompt",
            "tools": ["tool1", "tool2"],
            "domain": "email|github|etc",
            "justification": "why needed"
        }}
    ]
}}

If no sub-agents are needed, return {{"suggested_subagents": []}}
"""
    return prompt


async def subagent_suggestor_stage(state: PlanState) -> PlanState:
    """
    Subagent Suggestor stage - suggests subagents based on tools.

    Args:
        state: Current workflow state

    Returns:
        Updated state with subagents_output
    """
    logger.info("[SubagentSuggestorStage] Starting subagent suggestion...")

    llm = state["llm"]
    tools_output = state.get("tools_output", {})
    planning_output = state.get("planning_output", {})

    # Build prompt
    prompt = build_subagent_suggestion_prompt(tools_output, planning_output)

    # Invoke LLM
    messages = [
        SystemMessage(content="You are an expert at designing modular AI agent architectures."),
        HumanMessage(content=prompt)
    ]

    logger.info("[SubagentSuggestorStage] Invoking LLM...")
    response = await llm.ainvoke(messages)

    content = response.content if hasattr(response, "content") else str(response)
    logger.info(f"[SubagentSuggestorStage] LLM response length: {len(content)} characters")

    # Parse JSON
    json_match = re.search(r'\{[\s\S]*\}', content)
    if not json_match:
        error_msg = "Subagent suggestor: LLM did not return valid JSON"
        logger.error(f"[SubagentSuggestorStage] {error_msg}")
        state["error"] = error_msg
        return state

    try:
        subagents_output = json.loads(json_match.group())
        suggested_subagents = subagents_output.get("suggested_subagents", [])

        logger.info(f"[SubagentSuggestorStage] Suggested {len(suggested_subagents)} subagents")

        for sa in suggested_subagents:
            logger.info(f"[SubagentSuggestorStage]   - {sa.get('name')}: {len(sa.get('tools', []))} tools")

        state["subagents_output"] = subagents_output
        logger.info("[SubagentSuggestorStage] Subagent suggestion completed")
        return state

    except json.JSONDecodeError as e:
        error_msg = f"Subagent suggestor: Failed to parse JSON - {e}"
        logger.error(f"[SubagentSuggestorStage] {error_msg}")
        state["error"] = error_msg
        return state
