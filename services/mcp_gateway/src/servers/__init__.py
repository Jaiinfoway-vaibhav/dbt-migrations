"""
MCP Server Configurations - Modular Structure

This module organizes MCP server configurations into logical groups:
- tier1_servers.py: Primary production servers (database, github, gmail, slack, zoom, zoho, clickup, calendar)
- tier2_servers.py: Secondary servers (teams, drive, jira, notion, azure-devops)
- demo_servers.py: Hardcoded demo servers (for showcasing capabilities)
- open_source_servers.py: Official Anthropic & community MCP servers (stdio-based)
"""

from .tier1_servers import TIER1_SERVERS
from .tier2_servers import TIER2_SERVERS
from .demo_servers import DEMO_SERVERS
from .open_source_servers import OPEN_SOURCE_SERVERS

# All servers combined (open-source servers are separate as they use stdio transport)
ALL_SERVERS = TIER1_SERVERS + TIER2_SERVERS + DEMO_SERVERS

# Full registry including stdio servers
ALL_SERVERS_WITH_OPEN_SOURCE = ALL_SERVERS + OPEN_SOURCE_SERVERS

__all__ = [
    "TIER1_SERVERS",
    "TIER2_SERVERS", 
    "DEMO_SERVERS",
    "OPEN_SOURCE_SERVERS",
    "ALL_SERVERS",
    "ALL_SERVERS_WITH_OPEN_SOURCE",
]

