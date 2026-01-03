"""LLM-based agent plan generation from natural language prompts."""

import json
import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
from dotenv import load_dotenv

from .models import AgentCapability, TrustLevel, ToolInfo, SubAgentInfo, AgentPlan
from .tool_manager import ToolManager

# Load .env file from project root
env_path = Path(__file__).parent.parent.parent.parent / ".env"
if env_path.exists():
    load_dotenv(env_path)
else:
    # Try loading from current directory
    load_dotenv()

logger = logging.getLogger(__name__)

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "anthropic/claude-sonnet-4")


class AgentPlanGenerator:
    """Generates comprehensive agent plans from natural language prompts using LLM."""

    def __init__(self):
        self.tool_manager = ToolManager()
        self._http_client: httpx.AsyncClient = None

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._http_client is None:
            self._http_client = httpx.AsyncClient(timeout=120.0)
        return self._http_client

    def _suggest_subagents_from_tools(
        self,
        validated_tools: List[ToolInfo],
        user_prompt: str,
        available_tools: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        Suggest sub-agents based on heuristics applied to validated tools.
        
        Heuristics:
        1. Workflow Pattern Detection: Tools that form clear workflows
        2. Domain Clustering: Group tools by server/domain (3+ tools per domain)
        3. Complexity Threshold: If 10+ tools, suggest splitting
        4. Tool Relationship Analysis: Tools frequently used together
        """
        suggestions = []
        
        if len(validated_tools) < 3:
            # Too few tools to warrant sub-agents
            return suggestions
        
        # 1. Domain Clustering: Group tools by server/domain
        domain_groups: Dict[str, List[ToolInfo]] = {}
        for tool in validated_tools:
            server = tool.server or "system"
            if server not in domain_groups:
                domain_groups[server] = []
            domain_groups[server].append(tool)
        
        # Suggest sub-agents for domains with 3+ tools
        for server, tools in domain_groups.items():
            if len(tools) >= 3 and server != "system":
                # Generate domain-specific sub-agent
                server_name_clean = server.replace("-mcp", "").replace("_", "-")
                subagent_name = f"{server_name_clean}-agent"
                
                # Determine domain-specific description and system prompt
                if "gmail" in server or "mail" in server:
                    description = "Manages email operations including reading, sending, and replying"
                    system_prompt = "You are an email management specialist. Handle email operations efficiently, including reading messages, sending emails, and replying to conversations."
                elif "github" in server:
                    description = "Manages GitHub repositories, issues, and code operations"
                    system_prompt = "You are a GitHub specialist. Manage repositories, issues, pull requests, and code-related operations effectively."
                elif "clickup" in server:
                    description = "Navigates ClickUp workspace structure and manages tasks"
                    system_prompt = "You are a ClickUp specialist. Navigate workspaces, spaces, folders, and lists to manage tasks effectively."
                elif "slack" in server:
                    description = "Manages Slack channels and messages"
                    system_prompt = "You are a Slack communication specialist. Manage channels, messages, and team communications effectively."
                elif "zoom" in server:
                    description = "Manages Zoom meetings and recordings"
                    system_prompt = "You are a Zoom meeting specialist. Handle meeting scheduling, recordings, and meeting-related operations."
                else:
                    description = f"Manages {server_name_clean} operations"
                    system_prompt = f"You are a {server_name_clean} specialist. Handle operations related to this service effectively."
                
                suggestions.append({
                    "name": subagent_name,
                    "description": description,
                    "system_prompt": system_prompt,
                    "tools": [tool.name for tool in tools],
                    "justification": f"Domain-specific agent for {server} with {len(tools)} related tools forming a cohesive workflow",
                })
                logger.info(f"💡 Heuristic: Suggested domain sub-agent '{subagent_name}' for {server} with {len(tools)} tools")
        
        # 2. Workflow Pattern Detection
        # Check for validate → execute patterns
        validation_tools = [t for t in validated_tools if "validate" in t.name.lower() or "check" in t.name.lower()]
        execution_tools = [t for t in validated_tools if "execute" in t.name.lower() or "run" in t.name.lower() or "create" in t.name.lower()]
        
        if validation_tools and execution_tools:
            suggestions.append({
                "name": "validation-agent",
                "description": "Validates inputs and operations before execution",
                "system_prompt": "You are a validation specialist. Validate inputs, queries, and operations to ensure they are safe and correct before execution.",
                "tools": [t.name for t in validation_tools],
                "justification": "Validation workflow pattern detected",
            })
            suggestions.append({
                "name": "execution-agent",
                "description": "Executes validated operations",
                "system_prompt": "You are an execution specialist. Execute validated operations and handle results effectively.",
                "tools": [t.name for t in execution_tools],
                "justification": "Execution workflow pattern detected",
            })
            logger.info(f"💡 Heuristic: Suggested workflow sub-agents (validation + execution)")
        
        # Check for navigation → action patterns (e.g., list_* → create_*)
        navigation_tools = [t for t in validated_tools if t.name.startswith("list_") or t.name.startswith("get_") or "search" in t.name.lower()]
        action_tools = [t for t in validated_tools if t.name.startswith("create_") or t.name.startswith("update_") or t.name.startswith("delete_") or t.name.startswith("send_")]
        
        if len(navigation_tools) >= 2 and len(action_tools) >= 1:
            # Check if they're from the same domain
            nav_servers = {t.server for t in navigation_tools if t.server}
            action_servers = {t.server for t in action_tools if t.server}
            common_servers = nav_servers & action_servers
            
            if common_servers:
                server = list(common_servers)[0]
                server_name_clean = server.replace("-mcp", "").replace("_", "-")
                suggestions.append({
                    "name": f"{server_name_clean}-navigation-agent",
                    "description": f"Navigates {server_name_clean} structure to find resources",
                    "system_prompt": f"You are a {server_name_clean} navigation specialist. Help users navigate and find the right resources before taking actions.",
                    "tools": [t.name for t in navigation_tools if t.server == server],
                    "justification": "Navigation workflow pattern detected",
                })
                suggestions.append({
                    "name": f"{server_name_clean}-action-agent",
                    "description": f"Performs actions on {server_name_clean} resources",
                    "system_prompt": f"You are a {server_name_clean} action specialist. Perform create, update, and delete operations on resources.",
                    "tools": [t.name for t in action_tools if t.server == server],
                    "justification": "Action workflow pattern detected",
                })
                logger.info(f"💡 Heuristic: Suggested navigation + action sub-agents for {server}")
        
        # 3. Complexity Threshold: If 10+ tools, suggest splitting by domain
        if len(validated_tools) >= 10:
            # Already handled by domain clustering above, but log it
            logger.info(f"💡 Heuristic: Agent has {len(validated_tools)} tools, domain clustering applied")
        
        # 4. Tool Relationship Analysis: Email workflow
        email_tools = [t for t in validated_tools if "email" in t.name.lower() or "message" in t.name.lower()]
        if len(email_tools) >= 3:
            # Check if we already suggested an email agent via domain clustering
            email_agent_exists = any("email" in sa.get("name", "") or "mail" in sa.get("name", "") for sa in suggestions)
            if not email_agent_exists:
                suggestions.append({
                    "name": "email-management-agent",
                    "description": "Manages complete email workflow from reading to sending",
                    "system_prompt": "You are an email management specialist. Handle the complete email workflow including reading messages, sending emails, and replying to conversations.",
                    "tools": [t.name for t in email_tools],
                    "justification": "Email workflow pattern detected (3+ email-related tools)",
                })
                logger.info(f"💡 Heuristic: Suggested email workflow sub-agent")
        
        # Remove duplicates (by name)
        seen_names = set()
        unique_suggestions = []
        for sa in suggestions:
            if sa["name"] not in seen_names:
                seen_names.add(sa["name"])
                unique_suggestions.append(sa)
        
        return unique_suggestions

    async def generate_plan(
        self,
        user_prompt: str,
        user_id: Optional[str] = None,
    ) -> AgentPlan:
        """
        Generates a comprehensive agent plan from user prompt.

        Uses LLM to analyze the request and determine:
        - Agent name and description
        - Required tools (with justifications)
        - Sub-agents (if needed)
        - Capabilities
        - Trust level
        - System prompt outline

        Returns:
            AgentPlan with all details
        """
        # Get available tools (MCP, filesystem, custom)
        available_tools = await self.tool_manager.get_available_tools()
        
        # Get generated tools from registry if user_id provided
        generated_tools_list = []
        if user_id:
            try:
                from .tool_registry import ToolRegistry
                tool_registry = ToolRegistry()
                generated_tools = await tool_registry.get_available_tools(user_id, include_shared=True)
                generated_tools_list = [
                    f"- {t.get('tool_name')}: {t.get('tool_description', 'No description')} (type: generated, id: {t.get('tool_id')})"
                    for t in generated_tools
                ]
            except Exception as e:
                logger.warning(f"Failed to load generated tools: {e}")
        
        # Format tools list with server information for MCP tools
        tools_list_parts = []
        for t in available_tools:
            tool_name = t.get('name', '')
            tool_desc = t.get('description', 'No description')
            tool_type = t.get('type', 'unknown')
            server_name = t.get('server') or t.get('serverName')
            
            # If tool has a server but no type, assume it's an MCP tool
            if server_name and not tool_type:
                tool_type = 'mcp'
            
            if tool_type == 'mcp' and server_name:
                tools_list_parts.append(f"- {tool_name}: {tool_desc} (type: {tool_type}, server: {server_name})")
            else:
                tools_list_parts.append(f"- {tool_name}: {tool_desc} (type: {tool_type})")
        
        tools_list = "\n".join(tools_list_parts)
        
        if generated_tools_list:
            tools_list += "\n\nGenerated Tools (can be reused):\n" + "\n".join(generated_tools_list)
        
        # Create a map of available tool names for validation
        available_tool_names = {t.get('name') for t in available_tools}
        available_tool_names_lower = {name.lower() for name in available_tool_names}
        
        logger.info(f"Available tools for suggestion: {len(available_tools)} tools ({len([t for t in available_tools if t.get('type') == 'mcp'])} MCP, {len([t for t in available_tools if t.get('type') == 'filesystem'])} filesystem, {len([t for t in available_tools if t.get('type') == 'custom'])} custom)")

        # Build system prompt for LLM
        system_prompt = f"""You are an expert AI agent configuration specialist. Based on the user's request,
determine the best configuration for a new AI agent.

IMPORTANT: If the user mentions connecting to external services (email, code repositories, project management, etc.),
you MUST suggest MCP tools from the appropriate server (gmail-mcp, github-mcp, clickup-mcp, etc.), NOT knowledge_search
or filesystem tools. Only suggest knowledge_search if the user explicitly needs document/knowledge base search.

Available Tools:
{tools_list}

Available Capabilities: read, write, execute, communicate, analyze, generate

Trust Levels: untrusted, basic, verified, trusted, privileged

CRITICAL RULES:
1. You MUST ONLY suggest tools from the "Available Tools" list above
2. For MCP tools, you MUST include the EXACT "server" name as shown in the tool list (e.g., "gmail-mcp", "zoho-mail-mcp", "github-mcp", "zoom-mcp")
   - Server names ALWAYS end with "-mcp" (e.g., "gmail-mcp" NOT "gmail")
   - Copy the server name EXACTLY as it appears in the tool list
3. For custom/filesystem tools, do NOT include a "server" field (leave it null/empty)
4. Use the EXACT tool name as it appears in the available tools list
5. If a tool is not in the available list, DO NOT suggest it
6. DO NOT suggest filesystem tools (read_file, write_file, etc.) unless the agent explicitly needs file operations
7. Be selective - only suggest tools that are directly relevant to the agent's core purpose
8. **PRIORITY FOR EXTERNAL SERVICES**: If the user mentions email, code repositories, project management, or any external service integration, you MUST suggest MCP tools (not knowledge_search or filesystem tools)
   - Email → Use MCP tools from "gmail-mcp" or "zoho-mail-mcp" servers (list_messages, get_message, send_email, reply_to_email)
   - Code repositories → Use MCP tools from "github-mcp" server (list_repos, list_issues, search_code, get_repo)
   - Project management → Use MCP tools from "clickup-mcp" server (list_workspaces, list_tasks, get_my_tasks, create_task, update_task)
   - DO NOT default to knowledge_search for productivity/external service agents

Guidelines:
1. Choose tools that are relevant to the agent's purpose - ONLY suggest tools that are actually needed
2. Include justifications for each tool choice
3. Create sub-agents if the task requires specialized expertise
4. Set appropriate trust level based on required permissions
5. Be specific and practical - avoid suggesting unnecessary tools
6. For document analysis/knowledge base tasks, consider "knowledge_search" (custom tool)
7. Filesystem tools (read_file, write_file, glob, grep) should ONLY be suggested if the agent explicitly needs to:
   - Read or write files on the filesystem
   - Search through local files
   - Process file-based data
   DO NOT suggest filesystem tools for agents that primarily interact with APIs, databases, or external services

SUB-AGENT GUIDELINES:
Use sub-agents when the task requires:
1. **Specialized Expertise**: Tasks that need domain-specific knowledge or complex reasoning
   - Example: SQL query generation → "sql-query-agent" sub-agent with query_postgresql, get_schema_info tools
   - Example: Data schema analysis → "data-dictionary-agent" sub-agent with get_schema_info tool
   - Example: Code analysis → "code-analysis-agent" sub-agent with search_code, get_repo, list_issues tools

2. **Multi-Stage Workflows**: Processes with distinct phases that benefit from separation
   - Example: Validate → Execute → Analyze → "validation-agent", "execution-agent", "analysis-agent"
   - Example: Research → Summarize → "research-agent" (knowledge_search), "summarization-agent" (synthesis tools)
   - Example: Navigation → Action → "navigation-agent" (list_workspaces, list_spaces), "action-agent" (create_task, update_task)

3. **Domain Separation**: Different service domains that work independently
   - Example: Email handling + Code analysis → "email-agent" (list_messages, send_email) + "code-analysis-agent" (list_issues, search_code)
   - Example: Customer support + Technical support → "customer-support-agent" + "technical-support-agent"
   - Example: Project management across platforms → "clickup-agent" (ClickUp tools) + "github-agent" (GitHub tools)

4. **Complex Tool Combinations**: 3+ related tools that form a cohesive workflow
   - Example: list_workspaces + list_spaces + list_lists + list_tasks → "clickup-navigation-agent"
   - Example: list_messages + get_message + send_email + reply_to_email → "email-management-agent"
   - Example: list_repos + get_repo + list_issues + create_issue → "github-management-agent"

DO NOT create sub-agents for:
- Simple single-tool operations (e.g., just "list_messages" or "get_my_tasks")
- Unrelated tools that don't form a workflow
- Tasks that can be handled by the main agent directly
- When you have fewer than 3 tools total

Sub-agent structure:
- Each sub-agent should have a focused purpose (1-2 sentences)
- Sub-agents should have 1-5 tools (not too many, not too few)
- Sub-agent system prompts should be specific and actionable (2-3 sentences)
- Sub-agent names should be descriptive (e.g., "email-management-agent", not "agent1")

Respond with a JSON object containing:
{{
    "name": "agent name",
    "description": "what this agent does",
    "system_prompt": "detailed system prompt/instructions for the agent (2-4 sentences explaining its role, behavior, and how it should interact with users)",
    "tools": [
        {{
            "name": "tool_name",
            "description": "why this tool is needed",
            "type": "mcp|custom|filesystem|generated",
            "server": "server_name (if MCP tool)",
            "justification": "why this tool is needed"
        }}
    ],
    "sub_agents": [
        {{
            "name": "subagent-name",
            "description": "what this sub-agent does",
            "system_prompt": "detailed system prompt for sub-agent",
            "tools": ["tool1", "tool2"],
            "justification": "why this sub-agent is needed"
        }}
    ],
    "capabilities": ["read", "analyze"],
    "trust_level": "basic",
    "estimated_credentials": [
        {{
            "type": "api_key",
            "name": "openai_api_key",
            "label": "OpenAI API Key",
            "description": "Required for AI capabilities",
            "required": true,
            "input_type": "password"
        }}
    ]
}}

Only include tools from the available list. Be specific and practical.

Examples:
- Customer support agent: Should suggest communication tools (email, chat APIs), NOT filesystem tools
- Document analyzer: Should suggest knowledge_search and possibly read_file if processing local files
- Email assistant: Should suggest email MCP tools with correct server names:
  * Gmail: {{"name": "list_messages", "server": "gmail-mcp", "type": "mcp"}}
  * Zoho Mail: {{"name": "list_messages", "server": "zoho-mail-mcp", "type": "mcp"}}
  * NOT filesystem tools unless file operations are needed
- Code generator: Should suggest filesystem tools (read_file, write_file) for reading/writing code files
- GitHub assistant: Should suggest {{"name": "list_issues", "server": "github-mcp", "type": "mcp"}}
- **Productivity/Day Planning Agent** (email + code + project management): MUST suggest MCP tools:
  * Email: {{"name": "list_messages", "server": "gmail-mcp", "type": "mcp"}}, {{"name": "get_message", "server": "gmail-mcp", "type": "mcp"}}
  * Code Repository: {{"name": "list_issues", "server": "github-mcp", "type": "mcp"}}, {{"name": "list_repos", "server": "github-mcp", "type": "mcp"}}
  * Project Management: {{"name": "get_my_tasks", "server": "clickup-mcp", "type": "mcp"}}, {{"name": "list_tasks", "server": "clickup-mcp", "type": "mcp"}}
  * DO NOT suggest knowledge_search unless explicitly needed for document analysis

Examples of when to use sub-agents:
- "Create a customer support agent": 
  Main agent: communication tools (email, chat)
  Sub-agents: [
    {{"name": "ticket-research-agent", "description": "Researches knowledge base for ticket resolution", "system_prompt": "You are a research specialist. Search the knowledge base to find relevant information for customer support tickets.", "tools": ["knowledge_search", "query_knowledge_base"], "justification": "Specialized knowledge retrieval"}},
    {{"name": "response-drafting-agent", "description": "Drafts professional customer responses", "system_prompt": "You are a customer communication specialist. Draft clear, professional responses to customer inquiries.", "tools": ["send_email"], "justification": "Focused on communication"}}
  ]

- "Create a data analysis agent":
  Main agent: orchestration and coordination
  Sub-agents: [
    {{"name": "sql-query-agent", "description": "Generates and validates SQL queries", "system_prompt": "You are a SQL specialist. Generate optimized SQL queries from natural language questions and validate them for safety.", "tools": ["query_postgresql"], "justification": "Requires SQL expertise"}}
  ]

- "Create a project management agent":
  Main agent: coordination and workflow management
  Sub-agents: [
    {{"name": "clickup-navigation-agent", "description": "Navigates ClickUp workspace structure", "system_prompt": "You are a ClickUp navigation specialist. Help users navigate workspaces, spaces, folders, and lists to find the right location for tasks.", "tools": ["list_workspaces", "list_spaces", "list_folders", "list_lists"], "justification": "Complex navigation workflow requires specialized agent"}},
    {{"name": "github-integration-agent", "description": "Manages GitHub repositories and issues", "system_prompt": "You are a GitHub specialist. Manage repositories, issues, and pull requests effectively.", "tools": ["list_issues", "create_issue", "list_repos"], "justification": "Different domain from ClickUp"}}
  ]

- "Create a unified productivity agent":
  Main agent: coordination across services
  Sub-agents: [
    {{"name": "email-management-agent", "description": "Handles all email operations", "system_prompt": "You are an email management specialist. Handle reading, sending, and replying to emails efficiently.", "tools": ["list_messages", "get_message", "send_email", "reply_to_email"], "justification": "Complete email workflow"}},
    {{"name": "task-management-agent", "description": "Manages tasks across project management tools", "system_prompt": "You are a task management specialist. Help users organize and track tasks in ClickUp.", "tools": ["list_workspaces", "list_tasks", "create_task", "update_task"], "justification": "Task management workflow"}}
  ]

- "Create an agent to connect with email, code repository, and project management for day planning":
  Main agent: day planning and coordination
  Tools: [
    {{"name": "list_messages", "server": "gmail-mcp", "type": "mcp", "justification": "Read emails to identify urgent items"}},
    {{"name": "get_message", "server": "gmail-mcp", "type": "mcp", "justification": "Get email details for prioritization"}},
    {{"name": "list_issues", "server": "github-mcp", "type": "mcp", "justification": "Check GitHub issues for urgent code tasks"}},
    {{"name": "get_my_tasks", "server": "clickup-mcp", "type": "mcp", "justification": "Get assigned tasks for day planning"}},
    {{"name": "list_tasks", "server": "clickup-mcp", "type": "mcp", "justification": "List all tasks to assess workload"}}
  ]
  Sub-agents: [] (optional, can use sub-agents for complex workflows)
  Note: This example shows that for productivity agents connecting to external services, MCP tools are REQUIRED. DO NOT suggest knowledge_search unless the user explicitly needs document/knowledge base search.
"""

        try:
            client = await self._get_client()

            if not OPENROUTER_API_KEY:
                raise ValueError("OPENROUTER_API_KEY not set")

            response = await client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": OPENROUTER_MODEL,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.3,
                    "max_tokens": 2000,
                },
            )
            response.raise_for_status()
            result = response.json()
            content = result["choices"][0]["message"]["content"]

            # Log raw LLM response for debugging
            logger.info(f"📝 LLM response length: {len(content)} characters")
            logger.debug(f"📝 LLM response (first 500 chars): {content[:500]}")

            # Parse JSON from response
            json_match = re.search(r'\{[\s\S]*\}', content)
            if not json_match:
                logger.error(f"❌ Could not find JSON in LLM response. Content preview: {content[:200]}")
                raise ValueError("Could not find JSON in LLM response")

            try:
                config = json.loads(json_match.group())
                logger.info(f"✅ Successfully parsed JSON from LLM response")
            except json.JSONDecodeError as e:
                logger.error(f"❌ Failed to parse JSON from LLM response: {e}")
                logger.error(f"   JSON match preview: {json_match.group()[:500]}")
                raise

            # Log what the LLM returned
            llm_tools = config.get("tools", [])
            logger.info(f"📋 LLM returned {len(llm_tools)} tools in plan")
            if llm_tools:
                logger.info(f"   Sample tools from LLM: {[t.get('name') for t in llm_tools[:5]]}")
                # Log detailed tool info for debugging
                for tool in llm_tools[:10]:  # Log first 10 tools
                    logger.info(f"   Tool: {tool.get('name')}, Type: {tool.get('type')}, Server: {tool.get('server')}, Justification: {tool.get('justification', 'N/A')[:50]}")
            
            # Validate and convert to AgentPlan - ONLY include tools that exist in available tools
            validated_tools = []
            for t in config.get("tools", []):
                tool_name = t.get("name", "")
                tool_type = t.get("type", "custom")
                server = t.get("server")
                
                # Check if tool exists in available tools
                tool_exists = False
                matching_tool = None
                
                # Tool name aliases/mappings for common variations
                # Maps LLM-suggested names to actual tool names
                tool_name_aliases = {
                    "get_tasks": ["list_tasks", "get_my_tasks"],
                    "list_repositories": ["list_repos"],
                    "send_message": ["send_email"],
                    "get_messages": ["list_messages"],
                    "list_pull_requests": ["list_pull_requests"],  # This one is correct
                    "search_code": ["search_code"],  # This one is correct
                }
                
                # Try exact match first, then try aliases
                possible_tool_names = [tool_name]
                if tool_name in tool_name_aliases:
                    possible_tool_names.extend(tool_name_aliases[tool_name])
                
                # For MCP tools, check by server and name
                if server and tool_type == "mcp":
                    # Normalize server names for comparison (handle gmail vs gmail-mcp)
                    normalized_suggested_server = server.lower().strip()
                    if not normalized_suggested_server.endswith('-mcp'):
                        # Try adding -mcp suffix if not present
                        normalized_suggested_server_with_suffix = f"{normalized_suggested_server}-mcp"
                    else:
                        normalized_suggested_server_with_suffix = normalized_suggested_server
                    
                    # Find matching tool with flexible server name matching
                    for possible_name in possible_tool_names:
                        for at in available_tools:
                            at_server = at.get('server')
                            if at.get('name') == possible_name and at_server:  # Ensure server is not None
                                at_server_lower = at_server.lower().strip()
                                # Check exact match or normalized match (gmail vs gmail-mcp)
                                if (at_server_lower == normalized_suggested_server or 
                                    at_server_lower == normalized_suggested_server_with_suffix or
                                    normalized_suggested_server == at_server_lower.replace('-mcp', '')):
                                    matching_tool = at
                                    tool_exists = True
                                    # Use the actual tool name, not the alias
                                    tool_name = possible_name
                                    break
                        if tool_exists:
                            break
                else:
                    # For custom/filesystem tools, check by name only
                    for possible_name in possible_tool_names:
                        matching_tool = next(
                            (at for at in available_tools if at.get('name') == possible_name),
                            None
                        )
                        if matching_tool:
                            tool_exists = True
                            # Use the actual tool name, not the alias
                            tool_name = possible_name
                            # Ensure type matches
                            if matching_tool.get('type') != tool_type:
                                logger.warning(f"Tool {tool_name} type mismatch: suggested {tool_type}, actual {matching_tool.get('type')}")
                            break
                
                if tool_exists:
                    # Log if we used an alias
                    original_name = t.get("name", "")
                    if original_name != tool_name:
                        logger.info(f"✅ Matched tool alias '{original_name}' -> '{tool_name}' (server: {server})")
                    
                    validated_tools.append(
                        ToolInfo(
                            name=tool_name,  # Use the actual tool name, not the alias
                            description=t.get("description", matching_tool.get("description", "") if matching_tool else ""),
                            type=matching_tool.get("type", tool_type) if matching_tool else tool_type,
                            server=server if server else None,
                            justification=t.get("justification", ""),
                        )
                    )
                else:
                    original_name = t.get("name", "")
                    logger.warning(f"LLM suggested tool '{original_name}' (type: {tool_type}, server: {server}) which is not in available tools. Skipping.")
                    # Log available tools for this server to help debug
                    if server:
                        server_tools = []
                        for at in available_tools:
                            at_server = at.get('server')
                            if at_server:  # Only check if server is not None
                                at_server_lower = at_server.lower()
                                server_lower = server.lower()
                                if (at_server_lower == server_lower or 
                                    at_server_lower == f"{server_lower}-mcp" or
                                    server_lower == at_server_lower.replace('-mcp', '')):
                                    server_tools.append(at.get('name'))
                        if server_tools:
                            logger.info(f"   Available tools for {server}: {', '.join(server_tools)}")
                        else:
                            # Show all available MCP servers
                            mcp_servers = set()
                            for at in available_tools:
                                at_server = at.get('server')
                                if at_server:
                                    mcp_servers.add(at_server)
                            if mcp_servers:
                                logger.info(f"   Available MCP servers: {', '.join(sorted(mcp_servers))}")
                            else:
                                logger.warning(f"   ⚠️  No MCP tools available! MCP Gateway might not be running.")
            
            tools = validated_tools
            
            if len(tools) == 0:
                logger.warning("No valid tools found in LLM response for main agent.")
                # Check if we have sub-agents with tools that we can extract
                llm_sub_agents_raw = config.get("sub_agents", [])
                if llm_sub_agents_raw:
                    logger.info(f"   Main agent has 0 tools, but found {len(llm_sub_agents_raw)} sub-agents. Will extract tools from sub-agents after validation.")

            # Generate heuristic-based sub-agent suggestions
            heuristic_subagents = self._suggest_subagents_from_tools(validated_tools, user_prompt, available_tools)
            
            # Parse and validate LLM-suggested sub-agents
            llm_sub_agents = []
            llm_sub_agents_raw = config.get("sub_agents", [])
            logger.info(f"📋 LLM returned {len(llm_sub_agents_raw)} sub-agents in plan")
            if llm_sub_agents_raw:
                for sa in llm_sub_agents_raw:
                    sa_tools = sa.get("tools", [])
                    logger.info(f"   Sub-agent '{sa.get('name', 'unnamed')}' has {len(sa_tools) if isinstance(sa_tools, list) else 0} tools: {sa_tools[:5] if isinstance(sa_tools, list) else 'invalid format'}")
            
            for sa in llm_sub_agents_raw:
                # Validate structure
                if not sa.get("name"):
                    logger.warning("Skipping sub-agent without name")
                    continue
                
                # Validate and map sub-agent tool names
                validated_subagent_tools = []
                subagent_tools = sa.get("tools", [])
                
                if not isinstance(subagent_tools, list):
                    logger.warning(f"Sub-agent {sa.get('name')} has invalid tools format, skipping")
                    continue
                
                # Tool name aliases (same as main tools)
                tool_name_aliases = {
                    "get_tasks": ["list_tasks", "get_my_tasks"],
                    "list_repositories": ["list_repos"],
                    "send_message": ["send_email"],
                    "get_messages": ["list_messages"],
                    "list_pull_requests": ["list_pull_requests"],
                    "search_code": ["search_code"],
                }
                
                for tool_name in subagent_tools:
                    if not isinstance(tool_name, str):
                        continue
                    
                    # Try exact match first, then aliases
                    possible_tool_names = [tool_name]
                    if tool_name in tool_name_aliases:
                        possible_tool_names.extend(tool_name_aliases[tool_name])
                    
                    tool_found = False
                    matching_tool = None
                    matched_name = None
                    
                    for possible_name in possible_tool_names:
                        # Check in available tools - for MCP tools, we need to find any matching tool
                        # (since sub-agent tools don't specify server, we accept any tool with matching name)
                        for at in available_tools:
                            if at.get('name') == possible_name:
                                matching_tool = at
                                matched_name = possible_name
                                tool_found = True
                                break
                        if tool_found:
                            break
                    
                    if tool_found and matching_tool:
                        validated_subagent_tools.append(matched_name)
                        if matched_name != tool_name:
                            logger.info(f"✅ Matched sub-agent tool alias '{tool_name}' -> '{matched_name}' (server: {matching_tool.get('server', 'N/A')})")
                        else:
                            logger.debug(f"✅ Validated sub-agent tool '{tool_name}' (server: {matching_tool.get('server', 'N/A')})")
                    else:
                        logger.warning(f"Sub-agent {sa.get('name')} references invalid tool '{tool_name}', skipping")
                        # Log available tool names for debugging
                        available_names = [at.get('name') for at in available_tools[:10]]
                        logger.debug(f"   Available tool names (sample): {available_names}")
                
                if not validated_subagent_tools:
                    logger.warning(f"Sub-agent {sa.get('name')} has no valid tools, skipping")
                    continue
                
                # Validate description and system_prompt
                description = sa.get("description", "")
                system_prompt = sa.get("system_prompt", "")
                
                if not description:
                    description = f"Specialized agent for {sa.get('name')}"
                    logger.warning(f"Sub-agent {sa.get('name')} missing description, using default")
                
                if not system_prompt:
                    system_prompt = f"You are a {sa.get('name')} specialist. Use your tools effectively to accomplish your specialized tasks."
                    logger.warning(f"Sub-agent {sa.get('name')} missing system_prompt, using default")
                
                llm_sub_agents.append({
                    "name": sa.get("name"),
                    "description": description,
                    "system_prompt": system_prompt,
                    "tools": validated_subagent_tools,
                    "justification": sa.get("justification", "Suggested by LLM"),
                })
                logger.info(f"✅ Validated sub-agent '{sa.get('name')}' with {len(validated_subagent_tools)} tools")
            
            # Validate heuristic sub-agents
            validated_heuristic_subagents = []
            for sa in heuristic_subagents:
                validated_tools = []
                for tool_name in sa.get("tools", []):
                    # Check if tool exists in available tools
                    matching_tool = next(
                        (at for at in available_tools if at.get('name') == tool_name),
                        None
                    )
                    if matching_tool:
                        validated_tools.append(tool_name)
                    else:
                        logger.warning(f"Heuristic sub-agent {sa.get('name')} references invalid tool '{tool_name}', skipping")
                
                if validated_tools:
                    sa["tools"] = validated_tools
                    validated_heuristic_subagents.append(sa)
                else:
                    logger.warning(f"Heuristic sub-agent {sa.get('name')} has no valid tools, skipping")
            
            # Merge LLM and heuristic suggestions (deduplicate by name)
            merged_subagents = {}
            for sa in llm_sub_agents:
                if sa.get("name"):
                    merged_subagents[sa["name"]] = sa
            
            for sa in validated_heuristic_subagents:
                if sa.get("name") and sa["name"] not in merged_subagents:
                    merged_subagents[sa["name"]] = sa
                    logger.info(f"Added heuristic sub-agent: {sa['name']}")
            
            # Convert to SubAgentInfo objects
            sub_agents = [
                SubAgentInfo(
                    name=sa.get("name", ""),
                    description=sa.get("description", ""),
                    system_prompt=sa.get("system_prompt", ""),
                    tools=sa.get("tools", []),
                    justification=sa.get("justification", ""),
                )
                for sa in merged_subagents.values()
            ]
            
            if sub_agents:
                logger.info(f"Generated {len(sub_agents)} sub-agents ({len(llm_sub_agents)} from LLM, {len(validated_heuristic_subagents)} from heuristics)")
            
            # If main agent has no tools but sub-agents have tools, extract tools from sub-agents
            # This handles cases where LLM puts all tools in sub-agents instead of main agent
            if len(tools) == 0 and sub_agents:
                logger.info(f"   Main agent has 0 tools, extracting tools from {len(sub_agents)} sub-agents...")
                extracted_tools = set()
                for sa in sub_agents:
                    for tool_name in sa.tools:
                        extracted_tools.add(tool_name)
                
                # Convert extracted tool names to ToolInfo objects
                for tool_name in extracted_tools:
                    # Find the tool in available tools
                    matching_tool = next(
                        (at for at in available_tools if at.get('name') == tool_name),
                        None
                    )
                    if matching_tool:
                        tools.append(
                            ToolInfo(
                                name=tool_name,
                                description=matching_tool.get("description", ""),
                                type=matching_tool.get("type", "custom"),
                                server=matching_tool.get("server"),
                                justification=f"Extracted from sub-agents",
                            )
                        )
                
                if tools:
                    logger.info(f"   ✅ Extracted {len(tools)} tools from sub-agents to main agent")
                else:
                    logger.warning(f"   ⚠️  Could not extract any valid tools from sub-agents")

            capabilities = [
                AgentCapability(c) for c in config.get("capabilities", ["read"])
            ]

            trust_level = TrustLevel(config.get("trust_level", "basic"))

            # Get system_prompt from config, or generate a default one if not provided
            system_prompt = config.get("system_prompt")
            if not system_prompt:
                # Generate a default system prompt based on name and description
                agent_name = config.get("name", "Dynamic Agent")
                agent_description = config.get("description", user_prompt)
                system_prompt = f"You are {agent_name}. {agent_description}. Use your available tools to help users accomplish their tasks effectively and efficiently."
                logger.info(f"Generated default system prompt for agent: {agent_name}")
            
            plan = AgentPlan(
                name=config.get("name", "Dynamic Agent"),
                description=config.get("description", user_prompt),
                system_prompt=system_prompt,
                tools=tools,
                sub_agents=sub_agents,
                capabilities=capabilities,
                trust_level=trust_level,
                estimated_credentials=config.get("estimated_credentials", []),
            )

            logger.info(f"Generated plan for agent: {plan.name} with {len(tools)} validated tools (from {len(config.get('tools', []))} suggested by LLM)")
            if len(tools) < len(config.get('tools', [])):
                logger.warning(f"Filtered out {len(config.get('tools', [])) - len(tools)} invalid tools suggested by LLM")
            
            if sub_agents:
                logger.info(f"Plan includes {len(sub_agents)} sub-agents:")
                for sa in sub_agents:
                    logger.info(f"  - {sa.name}: {len(sa.tools)} tools ({', '.join(sa.tools[:3])}{'...' if len(sa.tools) > 3 else ''})")
            
            return plan

        except Exception as e:
            logger.error(f"Failed to generate plan: {e}")
            raise

    async def close(self):
        """Close HTTP client."""
        if self._http_client:
            await self._http_client.aclose()
            self._http_client = None

