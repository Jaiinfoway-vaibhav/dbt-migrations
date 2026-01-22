"""Tools Suggestor stage - suggests tools based on planning output."""

import json
import logging
import re
from typing import Dict, Any, List

from langchain_core.messages import SystemMessage, HumanMessage
from .state import PlanState
from ..summary_compaction import summarize_conversation_history, should_trigger_summarization
from ..tool_dependency_resolver import (
    resolve_prerequisite_tools,
    merge_tools_with_prerequisites
)

logger = logging.getLogger(__name__)


def build_tools_suggestion_prompt(
    planning_output: Dict[str, Any],
    available_tools: List[Dict[str, Any]],
    conversation_history: list = None
) -> str:
    """Build prompt for tools suggestion."""

    # Group tools by server for better organization
    tools_by_server: Dict[str, List[Dict[str, Any]]] = {}
    tools_by_type = {"custom": [], "filesystem": []}
    
    for tool in available_tools:
        tool_type = tool.get("type", "custom")
        server = tool.get("server", "")
        
        if tool_type == "mcp" and server:
            if server not in tools_by_server:
                tools_by_server[server] = []
            tools_by_server[server].append(tool)
        elif tool_type == "filesystem":
            tools_by_type["filesystem"].append(tool)
        else:
            tools_by_type["custom"].append(tool)

    # Format tools with detailed information including schemas
    def format_tool(tool: Dict[str, Any]) -> str:
        name = tool.get("name", "")
        desc = tool.get("description", "")
        server = tool.get("server", "")
        input_schema = tool.get("inputSchema") or tool.get("input_schema", {})
        params = input_schema.get("properties", {}) if isinstance(input_schema, dict) else {}
        
        lines = [f"  - {name}"]
        if server:
            lines.append(f"    Server: {server}")
        lines.append(f"    Description: {desc}")
        
        if params:
            lines.append(f"    Parameters:")
            for param_name, param_info in params.items():
                param_type = param_info.get("type", "string") if isinstance(param_info, dict) else "string"
                param_desc = param_info.get("description", "") if isinstance(param_info, dict) else ""
                required = param_info.get("required", []) if isinstance(param_info, dict) and isinstance(input_schema, dict) else []
                is_required = param_name in required if isinstance(required, list) else False
                req_marker = " (required)" if is_required else " (optional)"
                lines.append(f"      • {param_name} ({param_type}){req_marker}: {param_desc}")
        
        return "\n".join(lines)

    # Build tools list grouped by server
    tools_list = ""
    
    # MCP Tools grouped by server
    if tools_by_server:
        tools_list += "MCP Tools (Grouped by Server):\n\n"
        for server, server_tools in sorted(tools_by_server.items()):
            server_display = server.replace("-mcp", "").replace("-", " ").title()
            tools_list += f"=== {server_display} ({server}) ===\n"
            for tool in server_tools:
                tools_list += format_tool(tool) + "\n\n"
    
    # Custom and filesystem tools
    if tools_by_type["custom"]:
        tools_list += "Custom Tools:\n"
        for tool in tools_by_type["custom"]:
            tools_list += format_tool(tool) + "\n\n"
    
    if tools_by_type["filesystem"]:
        tools_list += "Filesystem Tools:\n"
        for tool in tools_by_type["filesystem"]:
            tools_list += format_tool(tool) + "\n\n"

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

    # Build operation-to-tool matching examples
    domain = planning_output.get('domain', '').lower()
    operations = planning_output.get('primary_operations', [])
    
    examples = []
    if domain == "email" or any("email" in op.lower() for op in operations):
        examples.append("  - Operation: 'list emails' → Tool: list_gmail_messages (server: gmail-mcp) OR list_zoho_messages (server: zoho-mail-mcp)")
        examples.append("  - Operation: 'send email' → Tool: send_email (server: gmail-mcp or zoho-mail-mcp)")
        examples.append("  - CRITICAL: Gmail operations need gmail-mcp tools, Zoho operations need zoho-mail-mcp tools")
    if domain == "github" or any("repo" in op.lower() or "github" in op.lower() for op in operations):
        examples.append("  - Operation: 'list repositories' → Tool: list_repo (server: github-mcp)")
        examples.append("  - Operation: 'create issue' → Tool: create_issue (server: github-mcp)")
        examples.append("  - Operation: 'get repository details' → Tool: get_repo (server: github-mcp)")
    if domain == "clickup" or any("task" in op.lower() or "clickup" in op.lower() or "workspace" in op.lower() for op in operations):
        examples.append("  - Operation: 'list tasks' → Tool: list_tasks or get_my_tasks (server: clickup-mcp)")
        examples.append("  - Operation: 'create task' → Tool: create_task (server: clickup-mcp)")
        examples.append("  - Operation: 'list workspaces' → Tool: list_workspaces (server: clickup-mcp)")
        examples.append("  - Operation: 'get task details' → Tool: get_task (server: clickup-mcp)")
    if domain == "database" or any("query" in op.lower() or "database" in op.lower() for op in operations):
        examples.append("  - Operation: 'query database' → Tool: query_postgresql (server: null, type: custom)")
        examples.append("  - Operation: 'get schema info' → Tool: get_schema_info (server: null, type: custom)")
    
    examples_text = "\n".join(examples) if examples else "  - Match each operation to the most appropriate tool based on tool description and parameters"

    prompt = f"""Based on the planning output and conversation context, suggest tools that match the required operations.

Planning Output:
- Domain: {planning_output.get('domain')}
- Operations: {planning_output.get('primary_operations')}
- Workflow: {planning_output.get('workflow_steps')}

{conversation_context}Available Tools:
{tools_list}

CRITICAL RULES:
1. ONLY suggest tools from the available list above
2. Match tools to SPECIFIC operations from the planning output (not just domain keywords)
3. For MCP tools, include the EXACT server name as shown (e.g., "gmail-mcp", "github-mcp", "zoho-mail-mcp", "clickup-mcp")
4. CRITICAL: Match tools to the CORRECT server. Gmail operations need gmail-mcp tools, NOT zoho-mail-mcp tools. GitHub operations need github-mcp tools. ClickUp operations need clickup-mcp tools.
5. Review tool parameters to ensure the tool can perform the required operation
6. Provide clear justification linking each tool to a specific operation

Operation-to-Tool Matching Examples:
{examples_text}

Tool Selection Process:
1. For each operation in primary_operations, identify which tool(s) can perform it
2. Check tool parameters to ensure they support the operation
3. Verify the tool's server matches the operation's domain (Gmail → gmail-mcp, GitHub → github-mcp, ClickUp → clickup-mcp, etc.)
4. If multiple tools can perform the same operation, prefer the one with more specific parameters

Workflow and Prerequisite Thinking:
CRITICAL: Before suggesting tools, think about the complete workflow and what resources need to be discovered first.

1. **Resource Discovery**: Many tools require specific resource IDs (e.g., owner/repo, channel, message_id, meeting_id). 
   These IDs must be discovered first using enumeration/discovery tools.
   
2. **Parameter Dependencies**: Analyze what parameters each tool requires:
   - Tools requiring `owner` + `repo` → Need `list_repos` or `get_repo` first to discover repositories
   - Tools requiring `channel` → Need `list_channels` first to discover channels
   - Tools requiring `message_id` → Need `list_messages` or `search_emails` first to discover messages
   - Tools requiring `meeting_id` → Need `list_meetings` first to discover meetings
   - Tools requiring `folder_id` → Need `get_folders` first to discover folders
   - Tools requiring `slack_user_id` → Need `list_users` first to discover users
   - Tools requiring `team_id` → Need `list_workspaces` first to discover workspaces (ClickUp)
   - Tools requiring `space_id` → Need `list_spaces` first to discover spaces (ClickUp)
   - Tools requiring `list_id` → Need `list_lists` first to discover lists (ClickUp)
   - Tools requiring `task_id` → Need `list_tasks` or `get_my_tasks` first to discover tasks (ClickUp)

3. **Workflow Examples**:
   - "Review PRs" workflow:
     * First: `list_repos` (to discover which repositories exist)
     * Then: `list_pull_requests` (to find PRs in those repos)
     * Then: `get_pull_request`, `review_pr` (to review specific PRs)
   
   - "Send Slack message" workflow:
     * First: `list_channels` (to discover channel IDs)
     * Then: `send_message` (to send to specific channel)
   
   - "Get email details" workflow:
     * First: `list_messages` or `search_emails` (to discover message IDs)
     * Then: `get_message` (to get full email content)
   
   - "Create ClickUp task" workflow:
     * First: `list_workspaces` (to discover team_id)
     * Then: `list_spaces` (to discover space_id)
     * Then: `list_lists` (to discover list_id)
     * Then: `create_task` (to create task in specific list)
   
   - "Get ClickUp task details" workflow:
     * First: `get_my_tasks` or `list_tasks` (to discover task_id)
     * Then: `get_task` (to get full task details)

4. **Discovery Tool Pattern**: Tools starting with `list_*` or `get_*` that don't require resource IDs are typically discovery tools.
   These tools return lists/objects containing the IDs needed by other tools.

5. **Include Prerequisites**: When suggesting tools that require resource IDs, also suggest the discovery tools that provide those IDs.
   This ensures the agent can discover resources before operating on them.

Respond ONLY with JSON:
{{
    "suggested_tools": [
        {{
            "name": "exact_tool_name",
            "server": "server-name" or null,
            "type": "mcp|custom|filesystem",
            "justification": "why needed - link to specific operation",
            "operation": "which operation from planning this tool supports"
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

        # Resolve prerequisite tools based on parameter dependencies
        logger.info("[ToolsSuggestorStage] Resolving prerequisite tools...")
        prerequisite_tools, justification_log = await resolve_prerequisite_tools(
            validated_tools,
            available_tools,
            llm=llm  # Pass LLM for intelligent dependency analysis
        )

        if prerequisite_tools:
            # Merge prerequisites with suggested tools
            merged_tools = merge_tools_with_prerequisites(
                validated_tools,
                prerequisite_tools,
                justification_log
            )
            
            # Validate prerequisite tools exist in available_tools
            final_tools = []
            for tool in merged_tools:
                tool_name = tool.get("name", "")
                if tool_name in available_tool_names:
                    final_tools.append(tool)
                else:
                    logger.warning(
                        f"[ToolsSuggestorStage] Prerequisite tool not found: {tool_name}"
                    )
            
            tools_output["suggested_tools"] = final_tools
            tools_output["tool_count"] = len(final_tools)
            tools_output["prerequisite_tools_added"] = len(prerequisite_tools)
            tools_output["prerequisite_justifications"] = justification_log
            
            logger.info(
                f"[ToolsSuggestorStage] Added {len(prerequisite_tools)} prerequisite tools. "
                f"Total tools: {len(final_tools)}"
            )
        else:
            tools_output["prerequisite_tools_added"] = 0
            tools_output["prerequisite_justifications"] = []
            logger.info("[ToolsSuggestorStage] No prerequisite tools needed")

        state["tools_output"] = tools_output
        logger.info("[ToolsSuggestorStage] Tools suggestion completed")
        return state

    except json.JSONDecodeError as e:
        error_msg = f"Tools suggestor: Failed to parse JSON - {e}"
        logger.error(f"[ToolsSuggestorStage] {error_msg}")
        state["error"] = error_msg
        return state
