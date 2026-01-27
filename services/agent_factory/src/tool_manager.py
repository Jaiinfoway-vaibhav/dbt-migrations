"""Tool management for discovering and validating available tools."""

import logging
import os
from pathlib import Path
from typing import Any, Dict, List

import httpx
from dotenv import load_dotenv

# Load .env file from project root
env_path = Path(__file__).parent.parent.parent.parent / ".env"
if env_path.exists():
    load_dotenv(env_path)
else:
    # Try loading from current directory
    load_dotenv()

logger = logging.getLogger(__name__)

# External service URLs
MCP_GATEWAY_URL = os.getenv("MCP_GATEWAY_URL", "http://localhost:8005")


class ToolManager:
    """Manages available tools for dynamic agents."""

    def __init__(self):
        self._http_client: httpx.AsyncClient = None
        self._cached_tools: List[Dict[str, Any]] = []
        self._cache_timestamp: float = 0
        self._cache_ttl: float = 300  # 5 minutes

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._http_client is None:
            self._http_client = httpx.AsyncClient(timeout=60.0)
        return self._http_client

    async def get_available_tools(self, force_refresh: bool = False) -> List[Dict[str, Any]]:
        """
        Fetches tools from:
        - MCP Gateway (Gmail, GitHub, Zoho, etc.)
        - Custom tools (knowledge_search, etc.)
        - Filesystem tools (auto-added by Deep Agents)

        Returns cached tools if available and not expired.
        """
        import time

        # Return cached tools if still valid
        if not force_refresh and self._cached_tools:
            if time.time() - self._cache_timestamp < self._cache_ttl:
                return self._cached_tools

        mcp_tools = []
        try:
            client = await self._get_client()
            logger.info(f"🔍 [ToolManager] Fetching MCP tools from {MCP_GATEWAY_URL}/api/mcp/tools")
            response = await client.get(f"{MCP_GATEWAY_URL}/api/mcp/tools", timeout=15.0)
            response.raise_for_status()
            tools_data = response.json()
            raw_mcp_tools = tools_data.get("tools", [])
            logger.info(f"   ✅ Received {len(raw_mcp_tools)} tools from MCP Gateway")
            
            # ALLOWED servers for tool suggestions (only these will be included)
            ALLOWED_SERVERS = {
                "database-mcp",
                "github-mcp",
                "gmail-mcp",
                "zoho-mail-mcp",
                "slack-mcp",
                "zoom-mcp",
                "clickup-mcp",
            }
            
            # Add type field to MCP tools and ensure server field is present
            # Filter to only include tools from allowed servers
            mcp_tools = [
                {
                    **tool,
                    "type": "mcp",  # Ensure all MCP tools have type field
                    "server": tool.get("server"),  # Ensure server field is present
                }
                for tool in raw_mcp_tools
                if tool.get("server") and tool.get("server") in ALLOWED_SERVERS  # Only include tools from allowed servers
            ]
            filtered_count = len(raw_mcp_tools) - len(mcp_tools)
            logger.info(f"   ✅ Processed {len(mcp_tools)} MCP tools from allowed servers (filtered {filtered_count} tools from other servers)")
        except httpx.ConnectError as e:
            logger.error(f"❌ [ToolManager] Cannot connect to MCP Gateway at {MCP_GATEWAY_URL}: {e}")
            logger.error(f"   💡 Make sure MCP Gateway is running on port 8005")
        except httpx.TimeoutException as e:
            logger.error(f"❌ [ToolManager] Timeout connecting to MCP Gateway at {MCP_GATEWAY_URL}: {e}")
            logger.error(f"   💡 MCP Gateway might be slow or overloaded")
        except Exception as e:
            # MCP Gateway not available - log warning but continue
            # Service can work with just filesystem and custom tools
            logger.warning(f"⚠️  [ToolManager] MCP Gateway error at {MCP_GATEWAY_URL}: {e}. Continuing with filesystem and custom tools only.")

        try:
            # Add filesystem tools (always available with Deep Agents)
            filesystem_tools = [
                {
                    "name": "ls",
                    "description": "List files and directories",
                    "type": "filesystem",
                    "server": None,
                },
                {
                    "name": "read_file",
                    "description": "Read file contents",
                    "type": "filesystem",
                    "server": None,
                },
                {
                    "name": "write_file",
                    "description": "Write content to file",
                    "type": "filesystem",
                    "server": None,
                },
                {
                    "name": "edit_file",
                    "description": "Edit file contents",
                    "type": "filesystem",
                    "server": None,
                },
                {
                    "name": "glob",
                    "description": "Search files by pattern",
                    "type": "filesystem",
                    "server": None,
                },
                {
                    "name": "grep",
                    "description": "Search text in files",
                    "type": "filesystem",
                    "server": None,
                },
                {
                    "name": "execute",
                    "description": "Execute shell commands",
                    "type": "filesystem",
                    "server": None,
                },
            ]

            # Add custom tools (knowledge_search, insurance claim tools, etc.)
            custom_tools = [
                {
                    "name": "knowledge_search",
                    "description": "Search the knowledge base using RAG",
                    "type": "custom",
                    "server": None,
                },
                {
                    "name": "search_snowflake_policy",
                    "description": "Search policy database (Snowflake) for policy information using policy number, customer name, or device serial",
                    "type": "custom",
                    "server": None,
                },
                {
                    "name": "extract_text_from_document",
                    "description": "Extract text from uploaded document using OCR if needed",
                    "type": "custom",
                    "server": None,
                },
                {
                    "name": "query_pending_claims",
                    "description": "Query pending claims from database. Returns count, list of claims, and summary statistics",
                    "type": "custom",
                    "server": None,
                },
                {
                    "name": "process_claim",
                    "description": "Process a single claim through verification and decision workflow. Returns decision (APPROVE/REJECT/NEEDS_INFO) with reasoning. Note: HIL approval required if claim_amount > threshold",
                    "type": "custom",
                    "server": None,
                },
                {
                    "name": "record_claim_decision",
                    "description": "Record claim decision in database for audit trail. Requires HIL approval for database writes",
                    "type": "custom",
                    "server": None,
                },
            ]

            all_tools = mcp_tools + filesystem_tools + custom_tools

            # Update cache
            self._cached_tools = all_tools
            self._cache_timestamp = time.time()

            logger.info(f"Fetched {len(all_tools)} available tools ({len(mcp_tools)} MCP, {len(filesystem_tools)} filesystem, {len(custom_tools)} custom)")
            return all_tools

        except Exception as e:
            logger.warning(f"Error building tools list: {e}")
            # Return cached tools if available, even if expired
            if self._cached_tools:
                logger.info("Using cached tools due to error")
                return self._cached_tools
            # Return at least filesystem tools
            return filesystem_tools + custom_tools

    async def validate_tools(self, tool_names: List[str]) -> List[str]:
        """
        Validates that requested tools exist and are available.

        Returns list of valid tool names.
        """
        available_tools = await self.get_available_tools()
        available_tool_names = {t.get("name") for t in available_tools}

        valid_tools = [t for t in tool_names if t in available_tool_names]
        invalid_tools = set(tool_names) - set(valid_tools)

        if invalid_tools:
            logger.warning(f"Invalid tools requested: {invalid_tools}")

        return valid_tools

    async def get_tool_info(self, tool_name: str) -> Dict[str, Any]:
        """Get information about a specific tool."""
        tools = await self.get_available_tools()
        for tool in tools:
            if tool.get("name") == tool_name:
                return tool
        return {}

    async def close(self):
        """Close HTTP client."""
        if self._http_client:
            await self._http_client.aclose()
            self._http_client = None

