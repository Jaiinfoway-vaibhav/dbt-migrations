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

    # Build tool details for subagent prompts
    tool_details_map = {}
    for tool in suggested_tools:
        tool_name = tool.get("name", "")
        tool_details_map[tool_name] = {
            "description": tool.get("justification", tool.get("description", "")),
            "server": tool.get("server"),
        }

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
- CRITICAL: Ensure tools match the subagent's domain (Gmail tools for Gmail subagent, GitHub tools for GitHub subagent)
- Generate comprehensive system prompts (5-10 sentences) that include:
  * Clear role definition with domain expertise
  * List of available tools with brief descriptions
  * Tool usage examples with parameters
  * Domain-specific best practices
  * Error handling guidance for that domain

System Prompt Guidelines:
Each subagent system prompt should be comprehensive and include:

1. Role Definition (1-2 sentences):
   "You are a [domain] specialist with expertise in [specific area]. Your role is to [primary function]."

2. Tool Access (1-2 sentences):
   "You have access to the following tools: [list tools]. Use these tools to [how to use them]."

3. Tool Usage Examples (2-3 sentences):
   "When the user asks to [operation], use [tool_name] with [parameters]. For example, to [example operation], call [tool_name]([example params])."

4. Best Practices (1-2 sentences):
   "[Domain-specific best practices]. Always [important guideline]."

5. Error Handling (1 sentence):
   "If a tool fails, [how to handle errors for this domain]."

Example of a good system prompt:
"You are a GitHub repository management specialist with expertise in repository operations, issue tracking, and code collaboration. Your role is to help users manage their GitHub repositories efficiently, create and manage issues, and analyze repository data.

You have access to the following tools: list_repo (list repositories), get_repo (get repository details), list_issues (list issues in a repository), and create_issue (create new issues). Use these tools to perform GitHub operations as requested by the user.

When the user asks to list repositories, use list_repo() to retrieve all repositories. To get details about a specific repository, use get_repo(owner='username', repo='repo-name'). To create a new issue, use create_issue(owner='username', repo='repo-name', title='Issue title', body='Issue description').

Always provide clear, descriptive issue titles and include relevant context in issue bodies. Reference related issues using #issue_number format.

If a tool fails due to authentication, inform the user they need to connect their GitHub account. If a repository is not found, verify the owner and repository name are correct."

Respond ONLY with JSON:
{{
    "suggested_subagents": [
        {{
            "name": "subagent-name",
            "description": "what it does",
            "system_prompt": "Comprehensive 5-10 sentence prompt following the guidelines above",
            "tools": ["tool1", "tool2"],
            "domain": "email|github|etc",
            "justification": "why needed"
        }}
    ]
}}

CRITICAL: Ensure tools in each subagent match the subagent's domain. For example:
- Gmail subagent should have gmail-mcp tools (list_gmail_messages, send_email from gmail-mcp)
- GitHub subagent should have github-mcp tools (list_repo, get_repo, create_issue from github-mcp)
- Zoho subagent should have zoho-mail-mcp tools (list_messages, get_message, search_emails, get_folders, get_account_info from zoho-mail-mcp)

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
