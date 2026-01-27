"""
Tool Dependency Resolver - automatically adds prerequisite tools based on parameter dependencies.

This module uses a LangChain agent with structured output (Pydantic models) to intelligently
extract tool dependencies from tool metadata. The LLM analyzes tool descriptions, parameter
descriptions, and identifies what parameters tools provide and what they require.

This approach is truly dynamic and works with any tool description format without hardcoded patterns.
"""

import logging
import hashlib
import json
import re
from typing import Dict, Any, List, Set, Tuple, Optional
from functools import lru_cache
from pydantic import BaseModel, Field
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_core.language_models import BaseChatModel
import os

logger = logging.getLogger(__name__)

# Simple in-memory cache for tool dependency analysis
# Will be initialized after Pydantic models are defined
_tool_analysis_cache: Dict[str, Any] = {}
_provider_analysis_cache: Dict[str, List[Dict[str, Any]]] = {}

# Cached LLM instance
_resolver_llm: Optional[BaseChatModel] = None


def _create_resolver_llm() -> BaseChatModel:
    """
    Create LLM instance for tool dependency resolver.
    Uses the same pattern as other agents in the codebase.
    """
    global _resolver_llm
    
    if _resolver_llm is not None:
        return _resolver_llm
    
    try:
        from langchain_openai import ChatOpenAI
        from langchain_anthropic import ChatAnthropic
        
        # Get LLM settings - prefer llm_factory (respects DEFAULT_LLM_PROVIDER)
        provider = None
        api_key = None
        model_name = None
        base_url = None
        
        # First, try to get from llm_factory (respects DEFAULT_LLM_PROVIDER env var)
        try:
            from services.agents.src.llm_factory import create_llm_settings
            llm_settings = create_llm_settings()
            provider = llm_settings.get("provider")
            api_key = llm_settings.get("api_key", "")
            model_name = llm_settings.get("model", "anthropic/claude-sonnet-4")
            base_url = llm_settings.get("base_url")
        except Exception as e:
            logger.warning(f"Failed to load LLM settings from llm_factory: {e}")
        
        # Fallback to environment variables if llm_factory didn't provide settings
        if not provider:
            provider = os.getenv("LLM_PROVIDER")
            if not provider:
                # Final fallback: check DEFAULT_LLM_PROVIDER
                from services.agents.src.config import get_settings, LLMProvider
                settings = get_settings()
                provider_map = {
                    LLMProvider.OPENAI: "openai",
                    LLMProvider.ANTHROPIC: "anthropic",
                    LLMProvider.OPENROUTER: "openrouter",
                    LLMProvider.OLLAMA: "ollama",
                }
                provider = provider_map.get(settings.default_llm_provider, "openrouter")
        
        if not api_key and provider != "ollama":
            api_key = os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY") or os.getenv("ANTHROPIC_API_KEY")
        
        if not model_name:
            model_name = os.getenv("LLM_MODEL", "anthropic/claude-sonnet-4")
        
        if not base_url:
            if provider == "openrouter":
                base_url = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
            elif provider == "ollama":
                base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        
        if not api_key and provider != "ollama":
            raise ValueError("No API key found. Please set OPENROUTER_API_KEY, OPENAI_API_KEY, or ANTHROPIC_API_KEY")
        
        # Create LLM based on provider
        if provider == "openai":
            _resolver_llm = ChatOpenAI(
                model=model_name,
                api_key=api_key,
                temperature=0.3,
            )
        elif provider == "anthropic":
            _resolver_llm = ChatAnthropic(
                model=model_name,
                api_key=api_key,
                temperature=0.3,
            )
        elif provider == "ollama":
            from langchain_ollama import ChatOllama
            base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
            model_name = os.getenv("OLLAMA_MODEL", "llama3.2:1b-instruct")
            _resolver_llm = ChatOllama(
                model=model_name,
                base_url=base_url,
                temperature=0.3,
            )
        else:  # openrouter or default
            _resolver_llm = ChatOpenAI(
                model=model_name,
                api_key=api_key,
                base_url=base_url,
                temperature=0.3,
            )
        
        logger.info(f"[ToolDependencyResolver] Created LLM instance: {provider}/{model_name}")
        return _resolver_llm
        
    except ImportError as e:
        raise ImportError(
            f"Failed to import LLM library. Make sure langchain-openai or langchain-anthropic is installed. {e}"
        )


# Common resource ID parameter patterns (exclude user_id, query, etc.)
RESOURCE_ID_PARAMETERS = {
    "owner", "repo", "channel", "message_id", "meeting_id", "folder_id",
    "slack_user_id", "team_id", "project", "repository_id", "issue_id",
    "pull_number", "commit_sha", "branch", "file_path"
}

# Common non-resource parameters (these don't need discovery tools)
NON_RESOURCE_PARAMETERS = {
    "user_id", "query", "search_key", "text", "body", "subject", "to",
    "cc", "bcc", "topic", "agenda", "duration", "timezone", "start_time",
    "limit", "per_page", "page_size", "max_results", "exclude_archived",
    "state", "type", "sort", "format", "from_date", "to_date"
}


# Pydantic models for structured LLM output
class ParameterProvider(BaseModel):
    """A tool that provides specific parameters."""
    tool_name: str = Field(description="Name of the tool that provides parameters")
    provided_parameters: List[str] = Field(description="List of parameter names this tool provides")
    confidence: str = Field(description="high|medium|low - confidence in this mapping")
    evidence: str = Field(description="Quote from tool description that supports this mapping")


class ToolDependencyInfo(BaseModel):
    """Information about what a tool provides and requires."""
    tool_name: str
    provides_parameters: List[str] = Field(
        description="Parameters this tool provides/returns (e.g., 'channel', 'owner', 'repo', 'message_id')"
    )
    requires_parameters: List[str] = Field(
        description="Resource ID parameters this tool requires (e.g., 'owner', 'repo', 'channel', 'message_id')"
    )
    referenced_tools: List[str] = Field(
        description="Other tools explicitly mentioned in descriptions (e.g., 'use list_channels tool first')"
    )
    is_discovery_tool: bool = Field(
        description="Whether this appears to be a discovery/enumeration tool that lists resources"
    )
    reasoning: str = Field(description="Brief explanation of the analysis")


class ToolDependencyAnalysis(BaseModel):
    """Analysis results for multiple tools."""
    tools: List[ToolDependencyInfo] = Field(description="Dependency information for each tool")


class ParameterProviderAnalysis(BaseModel):
    """Analysis of which tools provide specific parameters."""
    providers: List[ParameterProvider] = Field(
        description="Tools that provide the requested parameters"
    )


def extract_required_parameters(tool: Dict[str, Any]) -> Set[str]:
    """
    Extract required parameters from a tool's inputSchema.
    
    Args:
        tool: Tool dictionary with inputSchema or input_schema
        
    Returns:
        Set of required parameter names
    """
    input_schema = tool.get("inputSchema") or tool.get("input_schema", {})
    if not isinstance(input_schema, dict):
        return set()
    
    required = input_schema.get("required", [])
    if isinstance(required, list):
        return set(required)
    return set()


def format_tool_for_analysis(tool: Dict[str, Any]) -> str:
    """Format a tool dictionary into a readable string for LLM analysis."""
    name = tool.get("name", "")
    description = tool.get("description", "")
    server = tool.get("server", "")
    input_schema = tool.get("inputSchema") or tool.get("input_schema", {})
    
    lines = [f"Tool: {name}"]
    if server:
        lines.append(f"Server: {server}")
    lines.append(f"Description: {description}")
    
    if isinstance(input_schema, dict):
        properties = input_schema.get("properties", {})
        required = input_schema.get("required", [])
        
        if properties:
            lines.append("Parameters:")
            for param_name, param_info in properties.items():
                if isinstance(param_info, dict):
                    param_desc = param_info.get("description", "")
                    is_required = param_name in required if isinstance(required, list) else False
                    req_marker = " (REQUIRED)" if is_required else " (optional)"
                    lines.append(f"  - {param_name}{req_marker}: {param_desc}")
    
    return "\n".join(lines)


def _get_tool_cache_key(tool: Dict[str, Any]) -> str:
    """Generate a cache key for a tool based on its metadata."""
    # Use name, server, description, and required parameters as cache key
    key_data = {
        "name": tool.get("name", ""),
        "server": tool.get("server", ""),
        "description": tool.get("description", ""),
        "required": extract_required_parameters(tool)
    }
    key_str = json.dumps(key_data, sort_keys=True)
    return hashlib.md5(key_str.encode()).hexdigest()


def _get_provider_cache_key(required_params: Set[str], server: str, tools_count: int) -> str:
    """Generate a cache key for provider analysis."""
    key_data = {
        "params": sorted(required_params),
        "server": server,
        "tools_count": tools_count
    }
    key_str = json.dumps(key_data, sort_keys=True)
    return hashlib.md5(key_str.encode()).hexdigest()


async def analyze_tool_with_llm(
    tool: Dict[str, Any],
    llm: Optional[BaseChatModel] = None
) -> ToolDependencyInfo:
    """
    Use LLM to analyze a tool and extract dependency information.
    
    Args:
        tool: Tool dictionary to analyze
        llm: Optional LangChain chat model (if None, creates one internally)
        
    Returns:
        ToolDependencyInfo with extracted dependency information
    """
    # Create LLM if not provided
    if llm is None:
        llm = _create_resolver_llm()
    tool_text = format_tool_for_analysis(tool)
    
    prompt = f"""Analyze this tool and extract dependency information.

{tool_text}

Please identify:
1. What parameters this tool PROVIDES/RETURNS (e.g., if it lists channels, it provides 'channel' parameter)
2. What resource ID parameters this tool REQUIRES (e.g., owner, repo, channel, message_id, meeting_id)
3. Other tools explicitly mentioned in descriptions (e.g., "use list_channels tool first")
4. Whether this is a discovery/enumeration tool (tools that list resources without requiring resource IDs)

Focus on:
- Tool descriptions that mention "Returns X id" or "provides X"
- Parameter descriptions that say "obtain from Y tool" or "use Y tool first"
- Whether the tool requires resource IDs (like owner/repo, channel, message_id) or just lists them

Respond with structured information about what this tool provides and requires."""

    messages = [
        SystemMessage(content="You are an expert at analyzing tool dependencies. Extract what parameters tools provide and require from their descriptions."),
        HumanMessage(content=prompt)
    ]
    
    # Use structured output
    structured_llm = llm.with_structured_output(ToolDependencyInfo)
    result = await structured_llm.ainvoke(messages)
    print("ToolDependencyInfo result -. ", result)
    return result


async def analyze_tools_batch_with_llm(
    tools: List[Dict[str, Any]],
    llm: Optional[BaseChatModel] = None
) -> List[ToolDependencyInfo]:
    """
    Analyze multiple tools in a single LLM call for efficiency.
    
    Args:
        tools: List of tool dictionaries to analyze
        llm: Optional LangChain chat model (if None, creates one internally)
        
    Returns:
        List of ToolDependencyInfo for each tool
    """
    # Create LLM if not provided
    if llm is None:
        llm = _create_resolver_llm()
    tools_text = "\n\n".join([format_tool_for_analysis(tool) for tool in tools])
    
    prompt = f"""Analyze these tools and extract dependency information for each.

{tools_text}

For each tool, identify:
1. What parameters it PROVIDES/RETURNS (e.g., if it lists channels, it provides 'channel' parameter)
2. What resource ID parameters it REQUIRES (e.g., owner, repo, channel, message_id, meeting_id)
3. Other tools explicitly mentioned in descriptions (e.g., "use list_channels tool first")
4. Whether it is a discovery/enumeration tool (tools that list resources without requiring resource IDs)

Focus on:
- Tool descriptions that mention "Returns X id" or "provides X"
- Parameter descriptions that say "obtain from Y tool" or "use Y tool first"
- Whether the tool requires resource IDs (like owner/repo, channel, message_id) or just lists them

Return dependency information for ALL tools."""

    messages = [
        SystemMessage(content="You are an expert at analyzing tool dependencies. Extract what parameters each tool provides and requires from their descriptions."),
        HumanMessage(content=prompt)
    ]
    
    # Use structured output
    structured_llm = llm.with_structured_output(ToolDependencyAnalysis)
    result = await structured_llm.ainvoke(messages)
    
    return result.tools


async def find_providers_for_parameters_with_llm(
    required_params: Set[str],
    available_tools: List[Dict[str, Any]],
    llm: Optional[BaseChatModel] = None,
    server: str = None
) -> List[Dict[str, Any]]:
    """
    Use LLM to find which tools provide the required parameters.
    
    Args:
        required_params: Set of required parameter names
        available_tools: List of all available tools
        llm: Optional LangChain chat model (if None, creates one internally)
        server: Optional server name to filter tools by same server
        
    Returns:
        List of tools that provide the required parameters
    """
    # Create LLM if not provided
    if llm is None:
        llm = _create_resolver_llm()
    # Filter to resource ID parameters only
    resource_params = required_params & RESOURCE_ID_PARAMETERS
    
    if not resource_params:
        return []
    
    # Filter tools by server if specified
    server_tools = [
        tool for tool in available_tools
        if not server or tool.get("server", "") == server
    ]
    
    if not server_tools:
        return []
    
    # Check cache
    cache_key = _get_provider_cache_key(resource_params, server or "all", len(server_tools))
    if cache_key in _provider_analysis_cache:
        logger.debug(f"Using cached provider analysis for {resource_params}")
        return _provider_analysis_cache[cache_key]
    
    # Format tools for analysis
    tools_text = "\n\n".join([format_tool_for_analysis(tool) for tool in server_tools])
    params_text = ", ".join(sorted(resource_params))
    
    prompt = f"""Find which tools provide these required parameters: {params_text}

Available tools from server '{server or 'all'}':
{tools_text}

For each parameter, identify which tools provide it. A tool provides a parameter if:
- Its description mentions returning that parameter (e.g., "Returns channel 'id' field")
- It's a discovery/enumeration tool that lists resources containing that parameter
- Other tools reference it as a source for that parameter

CRITICAL: You MUST respond with valid JSON only, matching this exact structure:
{{
    "providers": [
        {{
            "tool_name": "tool_name_here",
            "provided_parameters": ["param1", "param2"],
            "confidence": "high|medium|low",
            "evidence": "quote from description"
        }}
    ]
}}

Return tools that provide ANY of the required parameters. Respond with JSON only, no markdown, no explanations."""

    messages = [
        SystemMessage(content="You are an expert at identifying which tools provide specific parameters. You MUST respond with valid JSON only, no markdown formatting."),
        HumanMessage(content=prompt)
    ]
    
    try:
        # Try structured output first
        try:
            structured_llm = llm.with_structured_output(ParameterProviderAnalysis)
            result = await structured_llm.ainvoke(messages)
        except (Exception, ValueError) as structured_error:
            # Fallback: Get raw response and parse JSON manually
            logger.warning(
                "[ToolDependencyResolver] Structured output failed, trying manual JSON parsing: %s",
                structured_error
            )
            raw_response = await llm.ainvoke(messages)
            response_content = raw_response.content if hasattr(raw_response, "content") else str(raw_response)
            
            # Try to extract JSON from markdown code blocks or plain text
            json_match = re.search(r'\{[\s\S]*\}', response_content)
            if json_match:
                json_str = json_match.group()
                try:
                    parsed_data = json.loads(json_str)
                    result = ParameterProviderAnalysis(**parsed_data)
                    logger.info("[ToolDependencyResolver] Successfully parsed JSON from LLM response")
                except (json.JSONDecodeError, ValueError) as parse_error:
                    logger.error(
                        "[ToolDependencyResolver] Failed to parse extracted JSON: %s. JSON string: %s",
                        parse_error,
                        json_str[:500]
                    )
                    raise ValueError(f"Could not parse JSON from LLM response: {parse_error}") from parse_error
            else:
                logger.error(
                    "[ToolDependencyResolver] Could not extract JSON from LLM response. Response: %s",
                    response_content[:1000]
                )
                raise ValueError(f"Could not extract JSON from LLM response: {response_content[:500]}")
        
        # Map provider tool names back to full tool dictionaries
        provider_tool_names = {p.tool_name for p in result.providers}
        provider_tools = [
            tool for tool in server_tools
            if tool.get("name", "") in provider_tool_names
        ]
        
        # Cache the result
        _provider_analysis_cache[cache_key] = provider_tools
        
        logger.info(
            f"[ToolDependencyResolver] LLM found {len(provider_tools)} provider tools for parameters {resource_params}: "
            f"{[p.tool_name for p in result.providers]}"
        )
        
        return provider_tools
    
    except Exception as e:
        # Log the complete raw response for debugging
        try:
            # Get raw response without structured output to see what LLM actually returned
            raw_response = await llm.ainvoke(messages)
            response_content = raw_response.content if hasattr(raw_response, "content") else str(raw_response)
            
            logger.error("LLM structured output failed for parameters %s: %s", resource_params, response_content)
        except Exception as log_error:
            logger.error(
                "[ToolDependencyResolver] Failed to get raw LLM response for logging: %s",
                log_error
            )
        raise


async def resolve_prerequisite_tools(
    suggested_tools: List[Dict[str, Any]],
    available_tools: List[Dict[str, Any]],
    llm: Optional[BaseChatModel] = None
) -> Tuple[List[Dict[str, Any]], List[str]]:
    """
    Resolve prerequisite tools based on parameter dependencies using LLM analysis.
    
    Args:
        suggested_tools: List of tools suggested by LLM (may not have full inputSchema)
        available_tools: List of all available tools (with full inputSchema)
        llm: Optional LangChain chat model for dependency analysis. If None, falls back to basic heuristics.
        
    Returns:
        Tuple of (prerequisite_tools, justification_log)
        - prerequisite_tools: List of additional tools needed
        - justification_log: List of strings explaining why each tool was added
    """
    prerequisite_tools = []
    justification_log = []
    
    # Create LLM if not provided
    if llm is None:
        llm = _create_resolver_llm()
    
    # Create a lookup map of available tools by (name, server)
    available_tools_map: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for tool in available_tools:
        tool_name = tool.get("name", "")
        tool_server = tool.get("server", "")
        available_tools_map[(tool_name, tool_server)] = tool
    
    # Track which tools are already suggested (by name + server)
    suggested_tool_keys = {
        (tool.get("name", ""), tool.get("server", ""))
        for tool in suggested_tools
    }
    
    # Collect all required parameters from suggested tools
    all_required_params = set()
    tools_by_server: Dict[str, List[Dict[str, Any]]] = {}
    
    for tool in suggested_tools:
        tool_name = tool.get("name", "")
        tool_server = tool.get("server", "")
        
        # Look up full tool definition
        full_tool = available_tools_map.get((tool_name, tool_server))
        if not full_tool:
            logger.warning(
                f"[ToolDependencyResolver] Could not find full definition for "
                f"{tool_name} (server: {tool_server}), skipping prerequisite check"
            )
            continue
        
        # Extract required parameters
        required_params = extract_required_parameters(full_tool)
        resource_params = required_params & RESOURCE_ID_PARAMETERS
        
        if resource_params:
            all_required_params.update(resource_params)
            if tool_server not in tools_by_server:
                tools_by_server[tool_server] = []
            tools_by_server[tool_server].append(full_tool)
    
    if not all_required_params:
        return [], []  # No resource IDs needed, no prerequisites
    
    # Use LLM to find provider tools if available
    if llm:
        try:
            # Group by server for more efficient analysis
            for server, server_tools in tools_by_server.items():
                server_required_params = set()
                for tool in server_tools:
                    required = extract_required_parameters(tool)
                    server_required_params.update(required & RESOURCE_ID_PARAMETERS)
                
                if server_required_params:
                    provider_tools = await find_providers_for_parameters_with_llm(
                        server_required_params,
                        available_tools,
                        llm,
                        server=server
                    )
                    
                    # Add provider tools that aren't already suggested
                    for provider_tool in provider_tools:
                        provider_name = provider_tool.get("name", "")
                        provider_server = provider_tool.get("server", "")
                        tool_key = (provider_name, provider_server)
                        
                        if tool_key not in suggested_tool_keys:
                            if not any(
                                pt.get("name") == provider_name and pt.get("server") == provider_server
                                for pt in prerequisite_tools
                            ):
                                prerequisite_tools.append(provider_tool)
                                justification = (
                                    f"Added {provider_name} (server: {provider_server}) because "
                                    f"it provides parameters needed by suggested tools"
                                )
                                justification_log.append(justification)
                                logger.info(f"[ToolDependencyResolver] {justification}")
                                suggested_tool_keys.add(tool_key)
        
        except Exception as e:
            logger.warning(
                f"[ToolDependencyResolver] LLM analysis failed: {e}. "
                f"Falling back to basic heuristics."
            )
            # Fall through to basic heuristics if LLM fails
    
    return prerequisite_tools, justification_log


def merge_tools_with_prerequisites(
    suggested_tools: List[Dict[str, Any]],
    prerequisite_tools: List[Dict[str, Any]],
    justification_log: List[str]
) -> List[Dict[str, Any]]:
    """
    Merge suggested tools with prerequisites, ensuring proper format.
    
    Args:
        suggested_tools: Original suggested tools (format: name, server, type, justification, operation)
        prerequisite_tools: Prerequisite tools from available_tools (full tool definitions)
        justification_log: Log of why prerequisites were added
        
    Returns:
        Merged list of tools with prerequisites (matching suggested_tools format)
    """
    # Convert prerequisite tools to the same format as suggested tools
    formatted_prerequisites = []
    for tool in prerequisite_tools:
        # Find matching justification from log
        tool_name = tool.get("name", "")
        tool_server = tool.get("server", "")
        matching_justification = next(
            (j for j in justification_log if tool_name in j and tool_server in j),
            f"Prerequisite tool for resource discovery: {tool.get('description', '')}"
        )
        
        formatted_tool = {
            "name": tool_name,
            "server": tool_server,
            "type": tool.get("type", "mcp"),
            "justification": matching_justification,
            "operation": "Resource discovery (prerequisite)"
        }
        formatted_prerequisites.append(formatted_tool)
    
    # Merge and return
    merged = suggested_tools + formatted_prerequisites
    
    if justification_log:
        logger.info(f"[ToolDependencyResolver] Added {len(formatted_prerequisites)} prerequisite tools")
        for log_entry in justification_log:
            logger.info(f"[ToolDependencyResolver]   {log_entry}")
    
    return merged
