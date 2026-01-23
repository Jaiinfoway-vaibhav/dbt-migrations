"""
MCP Gateway Client - Routes all integration calls through the MCP Gateway.

This client provides a unified interface for calling MCP tools through the gateway,
which properly routes to the individual MCP servers (Gmail, Slack, GitHub, etc.)

Benefits:
- Proper MCP protocol compliance
- User isolation via Nango connections
- Tool discovery
- Centralized error handling
- Supports all MCP servers (not just Gmail)
"""

import os
import logging
from typing import Any, Optional
from functools import lru_cache

logger = logging.getLogger(__name__)

# Try to import httpx
try:
    import httpx
    HTTPX_AVAILABLE = True
except ImportError:
    HTTPX_AVAILABLE = False
    logger.warning("httpx not available - MCP Gateway client will be limited")


# Configuration
MCP_GATEWAY_URL = os.getenv("MCP_GATEWAY_URL", "http://localhost:8005")
UI_API_URL = os.getenv("UI_API_URL", "http://localhost:3000")
TIMEOUT_SECONDS = 30.0


class MCPGatewayClient:
    """
    Client for interacting with the MCP Gateway.
    
    The MCP Gateway routes calls to individual MCP servers:
    - gmail-mcp (port 8771)
    - slack-mcp (port 8773)
    - github-mcp (port 8772)
    - zoom-mcp (port 8775)
    - etc.
    """
    
    def __init__(self, user_id: Optional[str] = None, session_id: Optional[str] = None):
        self.user_id = user_id
        self.session_id = session_id
        self._client: Optional[httpx.AsyncClient] = None
        
    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create async HTTP client."""
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=TIMEOUT_SECONDS)
        return self._client
    
    async def close(self):
        """Close the HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None
    
    async def call_tool(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        server: Optional[str] = None,
        connection_id: Optional[str] = None,
    ) -> dict[str, Any]:
        """
        Call an MCP tool through the gateway.
        
        Args:
            tool_name: Name of the tool (e.g., "send_email", "list_messages")
            arguments: Tool arguments
            server: Optional server name (auto-discovered if not provided)
            connection_id: Optional Nango connection ID for user isolation
            
        Returns:
            Tool result or error dict
        """
        if not HTTPX_AVAILABLE:
            return {"error": "httpx not available", "success": False}
        
        try:
            client = await self._get_client()
            
            payload = {
                "tool": tool_name,
                "arguments": arguments,
                "session_id": self.session_id,
            }
            
            if server:
                payload["server"] = server
            if connection_id:
                payload["connection_id"] = connection_id
                
            # Inject user_id into arguments for user isolation
            if self.user_id:
                payload["arguments"]["user_id"] = self.user_id
            
            logger.info(f"🚀 [MCP Gateway] Calling tool: {tool_name}")
            logger.info(f"   📋 Server: {server or 'auto-discover'}")
            logger.info(f"   📦 Arguments: {list(arguments.keys())}")
            
            response = await client.post(
                f"{MCP_GATEWAY_URL}/api/mcp/call",
                json=payload,
            )
            
            if response.status_code == 404:
                logger.warning(f"⚠️ MCP Gateway not available at {MCP_GATEWAY_URL}")
                return {
                    "error": "MCP Gateway not available. Please ensure the gateway is running.",
                    "success": False,
                    "fallback_available": True,
                }
            
            result = response.json()
            
            if result.get("success"):
                logger.info(f"✅ [MCP Gateway] Tool {tool_name} succeeded")
                return {
                    "success": True,
                    "result": result.get("result"),
                    "server": result.get("server"),
                    "execution_time_ms": result.get("execution_time_ms"),
                }
            else:
                logger.error(f"❌ [MCP Gateway] Tool {tool_name} failed: {result.get('error')}")
                return {
                    "success": False,
                    "error": result.get("error"),
                }
                
        except httpx.ConnectError as e:
            logger.warning(f"⚠️ Cannot connect to MCP Gateway: {e}")
            return {
                "error": f"Cannot connect to MCP Gateway at {MCP_GATEWAY_URL}",
                "success": False,
                "fallback_available": True,
            }
        except Exception as e:
            logger.exception(f"❌ Error calling MCP Gateway: {e}")
            return {"error": str(e), "success": False}
    
    async def list_tools(self, server: Optional[str] = None) -> list[dict]:
        """List available tools from the gateway."""
        if not HTTPX_AVAILABLE:
            return []
            
        try:
            client = await self._get_client()
            response = await client.get(f"{MCP_GATEWAY_URL}/api/mcp/tools")
            
            if response.status_code == 200:
                tools = response.json().get("tools", [])
                if server:
                    tools = [t for t in tools if t.get("server") == server]
                return tools
            return []
        except Exception as e:
            logger.error(f"Error listing tools: {e}")
            return []
    
    async def list_servers(self) -> list[dict]:
        """List available MCP servers."""
        if not HTTPX_AVAILABLE:
            return []
            
        try:
            client = await self._get_client()
            response = await client.get(f"{MCP_GATEWAY_URL}/api/mcp/servers")
            
            if response.status_code == 200:
                return response.json().get("servers", [])
            return []
        except Exception as e:
            logger.error(f"Error listing servers: {e}")
            return []
    
    async def check_health(self) -> dict:
        """Check MCP Gateway health."""
        if not HTTPX_AVAILABLE:
            return {"status": "unavailable", "reason": "httpx not installed"}
            
        try:
            client = await self._get_client()
            response = await client.get(f"{MCP_GATEWAY_URL}/health", timeout=5.0)
            
            if response.status_code == 200:
                return response.json()
            return {"status": "unhealthy", "status_code": response.status_code}
        except Exception as e:
            return {"status": "unavailable", "error": str(e)}


# ==================== TOOL WRAPPER FUNCTIONS ====================
# These functions wrap MCP Gateway calls for use in the agent

async def mcp_send_email(
    user_id: str,
    to: str,
    subject: str,
    body: str,
    cc: Optional[str] = None,
    bcc: Optional[str] = None,
) -> dict[str, Any]:
    """
    Send an email via Gmail MCP server.
    
    Uses the MCP Gateway to route to gmail-mcp server.
    Falls back to UI proxy if gateway unavailable.
    """
    client = MCPGatewayClient(user_id=user_id)
    
    try:
        arguments = {
            "to": to,
            "subject": subject,
            "body": body,
        }
        if cc:
            arguments["cc"] = cc
        if bcc:
            arguments["bcc"] = bcc
            
        result = await client.call_tool(
            tool_name="send_email",
            arguments=arguments,
            server="gmail-mcp",
        )
        
        # If gateway unavailable, try UI proxy fallback
        if result.get("fallback_available") and not result.get("success"):
            logger.info("📨 Falling back to UI proxy for email send")
            return await _fallback_send_email(user_id, to, subject, body, cc, bcc)
        
        return result
        
    finally:
        await client.close()


async def mcp_list_gmail_messages(
    user_id: str,
    max_results: int = 10,
    query: Optional[str] = None,
) -> dict[str, Any]:
    """List Gmail messages via MCP Gateway."""
    client = MCPGatewayClient(user_id=user_id)
    
    try:
        arguments = {"max_results": max_results}
        if query:
            arguments["query"] = query
            
        result = await client.call_tool(
            tool_name="list_messages",
            arguments=arguments,
            server="gmail-mcp",
        )
        
        # Fallback to UI proxy
        if result.get("fallback_available") and not result.get("success"):
            return await _fallback_list_gmail(user_id, max_results, query)
        
        return result
        
    finally:
        await client.close()


async def mcp_list_slack_channels(user_id: str) -> dict[str, Any]:
    """List Slack channels via MCP Gateway."""
    client = MCPGatewayClient(user_id=user_id)
    
    try:
        return await client.call_tool(
            tool_name="list_channels",
            arguments={},
            server="slack-mcp",
        )
    finally:
        await client.close()


async def mcp_send_slack_message(
    user_id: str,
    channel: str,
    message: str,
) -> dict[str, Any]:
    """Send a Slack message via MCP Gateway."""
    client = MCPGatewayClient(user_id=user_id)
    
    try:
        return await client.call_tool(
            tool_name="send_message",
            arguments={"channel": channel, "text": message},
            server="slack-mcp",
        )
    finally:
        await client.close()


async def mcp_list_github_repos(user_id: str) -> dict[str, Any]:
    """List GitHub repos via MCP Gateway."""
    client = MCPGatewayClient(user_id=user_id)
    
    try:
        return await client.call_tool(
            tool_name="list_repos",
            arguments={},
            server="github-mcp",
        )
    finally:
        await client.close()


async def mcp_list_zoom_meetings(
    user_id: str,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
) -> dict[str, Any]:
    """List Zoom meetings via MCP Gateway."""
    client = MCPGatewayClient(user_id=user_id)
    
    try:
        arguments = {}
        if from_date:
            arguments["from_date"] = from_date
        if to_date:
            arguments["to_date"] = to_date
            
        return await client.call_tool(
            tool_name="list_meetings",
            arguments=arguments,
            server="zoom-mcp",
        )
    finally:
        await client.close()


# ==================== FALLBACK FUNCTIONS ====================
# These use the UI proxy when MCP Gateway is unavailable

async def _fallback_send_email(
    user_id: str,
    to: str,
    subject: str,
    body: str,
    cc: Optional[str] = None,
    bcc: Optional[str] = None,
) -> dict[str, Any]:
    """Fallback: Send email via UI proxy."""
    if not HTTPX_AVAILABLE:
        return {"error": "httpx not available", "success": False}
        
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            payload = {
                "userId": user_id,
                "to": to,
                "subject": subject,
                "body": body,
            }
            if cc:
                payload["cc"] = cc
            if bcc:
                payload["bcc"] = bcc
                
            response = await client.post(
                f"{UI_API_URL}/api/nango/gmail/send",
                json=payload,
            )
            
            result = response.json()
            
            if response.status_code >= 400:
                return {
                    "success": False,
                    "error": result.get("error", "Failed to send email"),
                }
            
            return {
                "success": True,
                "message": f"Email sent to {to}",
                "messageId": result.get("messageId"),
            }
    except Exception as e:
        return {"error": str(e), "success": False}


async def _fallback_list_gmail(
    user_id: str,
    max_results: int = 10,
    query: Optional[str] = None,
) -> dict[str, Any]:
    """Fallback: List Gmail via UI proxy."""
    if not HTTPX_AVAILABLE:
        return {"error": "httpx not available", "success": False}
        
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            params = {"userId": user_id, "maxResults": str(max_results)}
            if query:
                params["q"] = query
                
            response = await client.get(
                f"{UI_API_URL}/api/nango/gmail/messages",
                params=params,
            )
            
            if response.status_code >= 400:
                return {"success": False, "error": "Failed to list messages"}
            
            data = response.json()
            return {
                "success": True,
                "messages": data.get("messages", []),
                "total": data.get("total", 0),
            }
    except Exception as e:
        return {"error": str(e), "success": False}


# ==================== UTILITY FUNCTIONS ====================

def is_gateway_available() -> bool:
    """
    Check if MCP Gateway is available (sync check for tool registration).
    
    Returns True if gateway URL is configured, actual availability
    is checked lazily on first call.
    """
    return bool(MCP_GATEWAY_URL) and HTTPX_AVAILABLE


@lru_cache(maxsize=1)
def get_gateway_url() -> str:
    """Get the MCP Gateway URL."""
    return MCP_GATEWAY_URL

