"""Tools Suggestor stage - suggests tools based on planning output."""

import json
import logging
import re
from typing import Dict, Any, List

from langchain_core.messages import SystemMessage, HumanMessage
from .state import PlanState
from ..summary_compaction import summarize_conversation_history, should_trigger_summarization

logger = logging.getLogger(__name__)


def build_tools_suggestion_prompt(
    planning_output: Dict[str, Any],
    available_tools: List[Dict[str, Any]],
    conversation_history: list = None
) -> str:
    """Build prompt for tools suggestion."""

    # Format available tools
    tools_by_type = {"mcp": [], "custom": [], "filesystem": []}
    for tool in available_tools:
        tool_type = tool.get("type", "custom")
        name = tool.get("name", "")
        desc = tool.get("description", "")
        server = tool.get("server", "")

        if tool_type == "mcp" and server:
            tools_by_type["mcp"].append(f"  - {name} (server: {server}): {desc}")
        elif tool_type == "filesystem":
            tools_by_type["filesystem"].append(f"  - {name}: {desc}")
        else:
            tools_by_type["custom"].append(f"  - {name}: {desc}")

    tools_list = ""
    if tools_by_type["mcp"]:
        tools_list += "MCP Tools:\n" + "\n".join(tools_by_type["mcp"]) + "\n\n"
    if tools_by_type["custom"]:
        tools_list += "Custom Tools:\n" + "\n".join(tools_by_type["custom"]) + "\n\n"
    if tools_by_type["filesystem"]:
        tools_list += "Filesystem Tools:\n" + "\n".join(tools_by_type["filesystem"])

    # Add conversation context if available - use summary compaction for long histories
    conversation_context = ""
    if conversation_history:
        # Check if we should summarize (if conversation is very long)
        should_summarize, token_count = should_trigger_summarization(
            conversation_history,
            max_tokens_before_summary=50000,  # Summarize if over 50k tokens
            model_name="gpt-4"
        )
        
        if should_summarize and len(conversation_history) > 10:
            # Use summary compaction to summarize older messages, preserve recent ones
            summary_result = summarize_conversation_history(
                conversation_history,
                summary_ratio=0.3,  # Keep 30% of original content
                preserve_recent=10,  # Keep last 10 messages intact
                language="english"
            )
            
            # Build context from summary + preserved messages
            context_parts = []
            if summary_result.get("summary"):
                summary_msg = summary_result["summary"]
                context_parts.append(f"[Summary of earlier conversation]\n{summary_msg.get('content', '')}")
            
            # Add preserved recent messages
            preserved = summary_result.get("preserved_messages", [])
            for msg in preserved:
                role = msg.get("role", "user")
                content = msg.get("content", "")
                if isinstance(content, str) and content.strip():
                    context_parts.append(f"{role.capitalize()}: {content}")
                elif isinstance(content, list):
                    # Handle MCP content format
                    text_parts = [item.get("text", "") for item in content if isinstance(item, dict) and "text" in item]
                    if text_parts:
                        context_parts.append(f"{role.capitalize()}: {' '.join(text_parts)}")
            
            if context_parts:
                conversation_context = f"""
Previous Conversation Context:
{chr(10).join(context_parts)}

"""
        else:
            # Short conversation - include all messages without truncation
            context_parts = []
            for msg in conversation_history:
                role = msg.get("role", "user")
                content = msg.get("content", "")
                if isinstance(content, str) and content.strip():
                    context_parts.append(f"{role.capitalize()}: {content}")
                elif isinstance(content, list):
                    # Handle MCP content format
                    text_parts = [item.get("text", "") for item in content if isinstance(item, dict) and "text" in item]
                    if text_parts:
                        context_parts.append(f"{role.capitalize()}: {' '.join(text_parts)}")
            
            if context_parts:
                conversation_context = f"""
Previous Conversation Context:
{chr(10).join(context_parts)}

"""

    prompt = f"""Based on the planning output and conversation context, suggest tools that match the required operations.

Planning Output:
- Domain: {planning_output.get('domain')}
- Operations: {planning_output.get('primary_operations')}
- Workflow: {planning_output.get('workflow_steps')}

{conversation_context}Available Tools:
{tools_list}

CRITICAL RULES:
1. ONLY suggest tools from the available list above
2. Match tools to SPECIFIC operations (not just domain keywords)
3. For MCP tools, include the exact server name as shown
4. Provide justification for each tool (which operation it supports)

Respond ONLY with JSON:
{{
    "suggested_tools": [
        {{
            "name": "exact_tool_name",
            "server": "server-name" or null,
            "type": "mcp|custom|filesystem",
            "justification": "why needed",
            "operation": "which operation from planning"
        }}
    ],
    "tool_groups": {{
        "domain1": ["tool1", "tool2"],
        "domain2": ["tool3"]
    }}
}}
"""
    return prompt


async def tools_suggestor_stage(state: PlanState) -> PlanState:
    """
    Tools Suggestor stage - suggests tools based on planning output.

    Args:
        state: Current workflow state

    Returns:
        Updated state with tools_output
    """
    logger.info("[ToolsSuggestorStage] Starting tools suggestion...")

    llm = state["llm"]
    planning_output = state.get("planning_output", {})
    available_tools = state["available_tools"]
    conversation_history = state.get("conversation_history", [])

    # Build prompt with conversation context
    prompt = build_tools_suggestion_prompt(planning_output, available_tools, conversation_history)

    # Invoke LLM
    messages = [
        SystemMessage(content="You are an expert at selecting the right tools for AI agents."),
        HumanMessage(content=prompt)
    ]

    logger.info("[ToolsSuggestorStage] Invoking LLM...")
    response = await llm.ainvoke(messages)

    content = response.content if hasattr(response, "content") else str(response)
    logger.info(f"[ToolsSuggestorStage] LLM response length: {len(content)} characters")

    # Parse JSON
    json_match = re.search(r'\{[\s\S]*\}', content)
    if not json_match:
        error_msg = "Tools suggestor: LLM did not return valid JSON"
        logger.error(f"[ToolsSuggestorStage] {error_msg}")
        state["error"] = error_msg
        return state

    try:
        tools_output = json.loads(json_match.group())
        suggested_tools = tools_output.get("suggested_tools", [])

        logger.info(f"[ToolsSuggestorStage] Suggested {len(suggested_tools)} tools")

        # Validate all tools exist in available_tools
        available_tool_names = {t.get("name") for t in available_tools}
        validated_tools = []

        for tool in suggested_tools:
            tool_name = tool.get("name", "")
            if tool_name in available_tool_names:
                validated_tools.append(tool)
                logger.debug(f"[ToolsSuggestorStage] ✓ Validated tool: {tool_name}")
            else:
                logger.warning(f"[ToolsSuggestorStage] ✗ Invalid tool (not in available list): {tool_name}")

        tools_output["suggested_tools"] = validated_tools
        tools_output["tool_count"] = len(validated_tools)

        logger.info(f"[ToolsSuggestorStage] Validated {len(validated_tools)}/{len(suggested_tools)} tools")

        state["tools_output"] = tools_output
        logger.info("[ToolsSuggestorStage] Tools suggestion completed")
        return state

    except json.JSONDecodeError as e:
        error_msg = f"Tools suggestor: Failed to parse JSON - {e}"
        logger.error(f"[ToolsSuggestorStage] {error_msg}")
        state["error"] = error_msg
        return state
