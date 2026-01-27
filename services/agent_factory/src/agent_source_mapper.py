"""Map agent tools to data sources for knowledge base filtering."""

import logging
from typing import List, Dict, Any

from .agent_loader import load_agent_from_db

logger = logging.getLogger(__name__)

# Mapping from MCP server names to source identifiers
MCP_SERVER_TO_SOURCE = {
    "github-mcp": "github",
    "gmail-mcp": "gmail",
    "slack-mcp": "slack",
    "zoho-mail-mcp": "zoho",
    "jira-mcp": "jira",
    "notion-mcp": "notion",
    "drive-mcp": "google_drive",
    "teams-mcp": "teams",
    "zoom-mcp": "zoom",
    "clickup-mcp": "clickup",
    "asana-mcp": "asana",
    "trello-mcp": "trello",
    "linear-mcp": "linear",
    "confluence-mcp": "confluence",
    "outlook-mcp": "outlook",
    "calendar-mcp": "calendar",
}


async def get_agent_sources(agent_id: str, user_id: str) -> List[str]:
    """
    Get list of data sources for an agent based on its tools.
    
    Maps agent's MCP tools to source identifiers (e.g., github-mcp → "github").
    Only returns sources that have corresponding MCP tools in the agent config.
    
    Args:
        agent_id: Agent ID
        user_id: User ID (for loading agent config)
    
    Returns:
        List of unique source identifiers (e.g., ["github", "gmail"])
    """
    try:
        # Load agent config
        agent_config = await load_agent_from_db(agent_id, user_id)
        
        # Extract tools from agent config
        tools = agent_config.get("tools", [])
        
        # Map MCP tools to sources
        sources = set()
        for tool in tools:
            tool_type = tool.get("type", "")
            tool_server = tool.get("server", "")
            
            # Only process MCP tools
            if tool_type == "mcp" and tool_server:
                # Map server name to source
                source = MCP_SERVER_TO_SOURCE.get(tool_server)
                if source:
                    sources.add(source)
                    logger.debug(f"Mapped tool {tool.get('name')} (server: {tool_server}) to source: {source}")
        
        sources_list = sorted(list(sources))
        logger.info(f"Agent {agent_id} has {len(sources_list)} sources: {sources_list}")
        
        return sources_list
        
    except Exception as e:
        logger.error(f"Error getting agent sources for agent {agent_id}: {e}", exc_info=True)
        # Return empty list on error (will result in no source filtering)
        return []


def get_source_from_mcp_server(mcp_server: str) -> str:
    """
    Get source identifier from MCP server name.
    
    Args:
        mcp_server: MCP server name (e.g., "github-mcp")
    
    Returns:
        Source identifier (e.g., "github") or None if not found
    """
    return MCP_SERVER_TO_SOURCE.get(mcp_server)
