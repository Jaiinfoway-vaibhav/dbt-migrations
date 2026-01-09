"""
Tool selection and validation utilities.
Filters and validates selected tools from available MCP tools.
"""

import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


async def filter_tools_by_selection(
    available_tools: List[Dict[str, Any]],
    selected_tools: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Filter available tools based on user selection.
    
    Args:
        available_tools: All available tools from MCP Gateway and custom tools
        selected_tools: User's selected tools in format:
            [
                {
                    "server": "gmail-mcp",
                    "tools": ["list_messages", "send_email"]
                },
                {
                    "server": "system",  # Custom/system tools
                    "tools": ["search_snowflake_policy", "process_claim"]
                },
                ...
            ]
    
    Returns:
        Filtered list of tools matching the selection
    """
    # Build a set of (server, tool_name) tuples for quick lookup
    # Also build a set of tool names for "system" server (custom tools)
    selected_set = set()
    system_tool_names = set()
    
    for selection in selected_tools:
        server = selection.get("server")
        tools = selection.get("tools", [])
        for tool_name in tools:
            if server == "system":
                # For "system" server, match against tools with server=None
                system_tool_names.add(tool_name)
            else:
                selected_set.add((server, tool_name))
    
    # Filter available tools
    filtered = []
    for tool in available_tools:
        server = tool.get("server") or tool.get("serverName")
        tool_name = tool.get("name")
        
        # Check if tool matches selection
        if (server, tool_name) in selected_set:
            filtered.append(tool)
        elif server is None and tool_name in system_tool_names:
            # Custom/system tools: match by name only when server is None
            filtered.append(tool)
        else:
            logger.debug(f"Tool {tool_name} from {server} not in selection, skipping")
    
    logger.info(f"🔍 [filter_tools_by_selection] Filtered {len(filtered)} tools from {len(available_tools)} available tools")
    logger.info(f"   Selected system tools: {system_tool_names}")
    logger.info(f"   Filtered tool names: {[t.get('name') for t in filtered]}")
    
    return filtered


def validate_selected_tools(
    selected_tools: List[Dict[str, Any]],
    available_tools: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Validate that all selected tools exist in available tools.
    
    Returns:
        {
            "valid": bool,
            "invalid_tools": List[Dict[str, str]],  # [{"server": "...", "tool": "..."}]
            "missing_servers": List[str],
            "validated_tools": List[Dict[str, Any]]
        }
    """
    # Build lookup map: (server, tool_name) -> tool
    # Also build a map for tools without servers (system/custom tools)
    available_map = {}
    system_tools_map = {}  # For tools with server=None or server="system"
    for tool in available_tools:
        server = tool.get("server") or tool.get("serverName")
        tool_name = tool.get("name")
        if tool_name:
            if server:
                available_map[(server, tool_name)] = tool
            else:
                # Tools without a server (custom/filesystem) - use "system" as key
                system_tools_map[tool_name] = tool
    
    invalid_tools = []
    missing_servers = []
    validated_tools = []
    
    for selection in selected_tools:
        server = selection.get("server")
        tools = selection.get("tools", [])
        
        if not server:
            continue
        
        # Special handling for "system" server (custom/filesystem tools)
        # These tools don't have a real MCP server, so we validate them differently
        if server == "system":
            # For system tools, check if tool exists in system_tools_map
            for tool_name in tools:
                if tool_name in system_tools_map:
                    validated_tools.append(system_tools_map[tool_name])
                else:
                    invalid_tools.append({
                        "server": server,
                        "tool": tool_name,
                    })
            continue
        
        # For MCP servers, check if server exists (at least one tool from this server)
        server_exists = any(
            (server, tool_name) in available_map
            for tool_name in tools
        )
        
        if not server_exists:
            missing_servers.append(server)
            continue
        
        # Validate each tool
        for tool_name in tools:
            key = (server, tool_name)
            if key in available_map:
                validated_tools.append(available_map[key])
            else:
                invalid_tools.append({
                    "server": server,
                    "tool": tool_name,
                })
    
    return {
        "valid": len(invalid_tools) == 0 and len(missing_servers) == 0,
        "invalid_tools": invalid_tools,
        "missing_servers": list(set(missing_servers)),
        "validated_tools": validated_tools,
    }


def group_tools_by_server(tools: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """
    Group tools by their server.
    
    Returns:
        {
            "gmail-mcp": [tool1, tool2, ...],
            "airtable-mcp": [tool3, ...],
            ...
        }
    """
    grouped = {}
    for tool in tools:
        server = tool.get("server") or tool.get("serverName")
        if not server:
            continue
        if server not in grouped:
            grouped[server] = []
        grouped[server].append(tool)
    return grouped

