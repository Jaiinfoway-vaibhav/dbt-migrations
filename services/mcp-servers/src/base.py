"""Base MCP Server class for all MCP server implementations."""

import json
import logging
from abc import ABC, abstractmethod
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class MCPRequest(BaseModel):
    """Standard MCP JSON-RPC request."""
    jsonrpc: str = "2.0"
    id: str
    method: str
    params: dict[str, Any] = Field(default_factory=dict)


class MCPResponse(BaseModel):
    """Standard MCP JSON-RPC response."""
    jsonrpc: str = "2.0"
    id: str
    result: dict[str, Any] | None = None
    error: dict[str, Any] | None = None


class BaseMCPServer(ABC):
    """
    Base class for MCP servers.

    Provides:
    - FastAPI app with CORS
    - Standard MCP endpoint (/mcp)
    - Health check endpoint (/health)
    - Tool routing infrastructure

    Subclasses must implement:
    - name: Server name
    - description: Server description
    - tools: List of tool definitions
    - handle_tool(): Tool execution logic
    """

    name: str = "base-mcp"
    description: str = "Base MCP Server"
    version: str = "1.0.0"

    def __init__(self):
        self.app = FastAPI(
            title=f"{self.name} MCP Server",
            description=self.description,
            version=self.version,
        )

        self.app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

        self._setup_routes()

    @property
    @abstractmethod
    def tools(self) -> list[dict[str, Any]]:
        """Return list of tool definitions."""
        pass

    @abstractmethod
    async def handle_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """
        Handle a tool call.

        Args:
            tool_name: Name of the tool to execute
            arguments: Tool arguments

        Returns:
            Tool result as a dict
        """
        pass

    def _setup_routes(self):
        """Set up FastAPI routes."""

        @self.app.post("/mcp")
        async def mcp_handler(request: MCPRequest) -> MCPResponse:
            """Handle MCP JSON-RPC requests."""
            try:
                if request.method == "tools/list":
                    return MCPResponse(
                        id=request.id,
                        result={"tools": self.tools},
                    )

                elif request.method == "tools/call":
                    tool_name = request.params.get("name")
                    arguments = request.params.get("arguments", {})
                    meta = request.params.get("_meta", {})

                    if not tool_name:
                        return MCPResponse(
                            id=request.id,
                            error={"code": -32602, "message": "Missing tool name"},
                        )

                    # Check if tool exists
                    tool_names = [t["name"] for t in self.tools]
                    if tool_name not in tool_names:
                        return MCPResponse(
                            id=request.id,
                            error={"code": -32601, "message": f"Unknown tool: {tool_name}"},
                        )

                    # Extract connection_id from meta for agent isolation
                    connection_id = meta.get("connection_id")
                    if connection_id:
                        # Add connection_id to arguments so tool handlers can use it
                        arguments["_connection_id"] = connection_id

                    # Execute tool
                    result = await self.handle_tool(tool_name, arguments)

                    # Check for error in result
                    is_error = False
                    if isinstance(result, dict) and "error" in result:
                        is_error = True

                    return MCPResponse(
                        id=request.id,
                        result={
                            "content": [{"type": "text", "text": json.dumps(result)}],
                            "isError": is_error,
                        },
                    )

                elif request.method == "resources/list":
                    return MCPResponse(
                        id=request.id,
                        result={"resources": getattr(self, "resources", [])},
                    )

                else:
                    return MCPResponse(
                        id=request.id,
                        error={"code": -32601, "message": f"Unknown method: {request.method}"},
                    )

            except Exception as e:
                logger.exception(f"MCP handler error: {e}")
                return MCPResponse(
                    id=request.id,
                    error={"code": -32603, "message": str(e)},
                )

        @self.app.get("/health")
        async def health_check():
            """Health check endpoint."""
            return {
                "status": "healthy",
                "service": self.name,
                "version": self.version,
            }

        @self.app.get("/")
        async def root():
            """Root endpoint with server info."""
            return {
                "name": self.name,
                "description": self.description,
                "version": self.version,
                "tools": [t["name"] for t in self.tools],
            }


def create_tool_schema(
    name: str,
    description: str,
    properties: dict[str, Any],
    required: list[str] | None = None,
) -> dict[str, Any]:
    """
    Helper to create a tool definition.

    Args:
        name: Tool name
        description: Tool description
        properties: JSON Schema properties
        required: List of required property names

    Returns:
        Tool definition dict
    """
    schema = {
        "name": name,
        "description": description,
        "inputSchema": {
            "type": "object",
            "properties": properties,
        },
    }

    if required:
        schema["inputSchema"]["required"] = required

    return schema
