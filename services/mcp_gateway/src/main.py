"""
MCP Gateway Service

Central router for all MCP communications. Routes MCP calls to appropriate
servers, handles service discovery, and provides a unified API for clients.
"""

import asyncio
import logging
import os
from datetime import datetime
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .registry import MCPRegistry
from .router import MCPRouter
from .connections import connection_manager
from .open_source_servers import (
    list_available_open_source_servers,
    get_server_config,
    ALL_OPEN_SOURCE_SERVERS,
)
from .process_manager import process_manager

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="MCP Gateway",
    description="Central router for Model Context Protocol communications",
    version="1.0.0",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize components
registry = MCPRegistry()
router = MCPRouter(registry)


# Request/Response Models
class MCPToolCall(BaseModel):
    """MCP tool call request."""
    server: str | None = None  # If None, auto-discover from tool name
    tool: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    session_id: str | None = None
    trace_id: str | None = None
    connection_id: str | None = None  # Optional: specific Nango connection ID for agent isolation


class MCPResourceRead(BaseModel):
    """MCP resource read request."""
    server: str
    uri: str
    session_id: str | None = None


class MCPBatchRequest(BaseModel):
    """Batch MCP requests for parallel execution."""
    requests: list[MCPToolCall]
    parallel: bool = True


class MCPResponse(BaseModel):
    """Standard MCP response."""
    id: str
    success: bool
    result: Any | None = None
    error: str | None = None
    server: str | None = None
    execution_time_ms: float | None = None


class ServerRegistration(BaseModel):
    """Server registration request."""
    name: str
    version: str
    description: str
    endpoint: str
    transport: str = "http"  # http, stdio, websocket
    tools: list[dict[str, Any]] = Field(default_factory=list)
    resources: list[dict[str, Any]] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


# Health check
@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "mcp-gateway",
        "timestamp": datetime.utcnow().isoformat(),
        "registered_servers": len(registry.servers),
    }


# Server Registration
@app.post("/api/mcp/servers/register")
async def register_server(registration: ServerRegistration):
    """Register a new MCP server."""
    try:
        await registry.register(
            name=registration.name,
            version=registration.version,
            description=registration.description,
            endpoint=registration.endpoint,
            transport=registration.transport,
            tools=registration.tools,
            resources=registration.resources,
            metadata=registration.metadata,
        )
        logger.info(f"Registered MCP server: {registration.name}")
        return {"success": True, "message": f"Server {registration.name} registered"}
    except Exception as e:
        logger.error(f"Failed to register server: {e}")
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.delete("/api/mcp/servers/{server_name}")
async def unregister_server(server_name: str):
    """Unregister an MCP server."""
    success = await registry.unregister(server_name)
    if not success:
        raise HTTPException(status_code=404, detail=f"Server {server_name} not found")
    return {"success": True, "message": f"Server {server_name} unregistered"}


@app.get("/api/mcp/servers")
async def list_servers():
    """List all registered MCP servers."""
    servers = await registry.list_servers()
    return {"servers": servers}


@app.get("/api/mcp/servers/{server_name}")
async def get_server(server_name: str):
    """Get details of a specific MCP server with dynamically discovered tools."""
    server = await registry.get_server(server_name)
    if not server:
        raise HTTPException(status_code=404, detail=f"Server {server_name} not found")
    
    # server is already a dict from registry.get_server()
    server_dict = server.copy()
    
    # Do dynamic discovery to get latest tools (like /api/mcp/tools does)
    try:
        discovered_tools = await asyncio.wait_for(
            router.list_tools(server_name),
            timeout=2.0  # 2 second timeout per server
        )
        # Update server dict with discovered tools
        server_dict["tools"] = discovered_tools
        logger.info(f"✅ [get_server] Discovered {len(discovered_tools)} tools for {server_name}")
    except asyncio.TimeoutError:
        logger.warning(f"⏱️ [get_server] Timeout discovering tools from {server_name}")
        # No fallback - if server is unreachable, return empty tools
        server_dict["tools"] = []
        server_dict["status"] = "unavailable"
    except Exception as e:
        logger.warning(f"⚠️ [get_server] Failed to discover tools for {server_name}: {e}")
        # No fallback - if server is unreachable, return empty tools
        server_dict["tools"] = []
        server_dict["status"] = "unavailable"
    
    return server_dict


# Tool Discovery
@app.get("/api/mcp/tools")
async def list_all_tools():
    """List all available tools across all servers."""
    # Use registry first (fast), then try dynamic discovery in parallel for available servers
    all_tools = []
    
    # Start with registry tools (fast, always available)
    for server_name, server in registry.servers.items():
        for tool in server.tools:
            all_tools.append({
                "server": server_name,
                "server_status": server.status,
                **tool,
            })
    
    # Try to refresh with dynamic discovery for available servers (in parallel, with timeout)
    available_servers = [
        (name, srv) for name, srv in registry.servers.items() 
        if srv.status == "available"
    ]
    
    if available_servers:
        async def discover_tools_for_server(server_name: str, _server):
            """Discover tools from a single server with timeout."""
            try:
                discovered_tools = await asyncio.wait_for(
                    router.list_tools(server_name),
                    timeout=2.0  # 2 second timeout per server
                )
                return (server_name, discovered_tools, None)
            except asyncio.TimeoutError:
                logger.debug(f"Timeout discovering tools from {server_name}")
                return (server_name, None, "timeout")
            except Exception as e:
                logger.debug(f"Error discovering tools from {server_name}: {e}")
                return (server_name, None, str(e))
        
        # Discover tools in parallel
        discovery_tasks = [
            discover_tools_for_server(name, srv) 
            for name, srv in available_servers
        ]
        results = await asyncio.gather(*discovery_tasks, return_exceptions=True)
        
        # Update tools with discovered ones (replace registry tools for servers that succeeded)
        for result in results:
            if isinstance(result, Exception):
                continue
            server_name, discovered_tools, _error = result
            if discovered_tools:
                # Remove registry tools for this server and add discovered ones
                all_tools = [
                    t for t in all_tools 
                    if t.get("server") != server_name
                ]
                for tool in discovered_tools:
                    all_tools.append({
                        "server": server_name,
                        "server_status": "available",
                        **tool,
                    })
    
    return {"tools": all_tools}


@app.get("/api/mcp/tools/search")
async def search_tools(query: str, category: str | None = None):
    """Search for tools by name or description."""
    tools = await registry.search_tools(query, category)
    return {"tools": tools}


@app.get("/api/mcp/tools/{tool_name}/server")
async def find_tool_server(tool_name: str):
    """Find which server provides a specific tool."""
    server = await registry.find_tool_server(tool_name)
    if not server:
        raise HTTPException(status_code=404, detail=f"Tool {tool_name} not found")
    return {"tool": tool_name, "server": server}


# Tool Execution
@app.post("/api/mcp/call", response_model=MCPResponse)
async def call_tool(request: MCPToolCall):
    """Call an MCP tool on any registered server."""
    request_id = request.trace_id or str(uuid4())
    start_time = datetime.utcnow()

    try:
        logger.info(f"🚀 [MCP Gateway] Received tool call: {request.tool}")
        logger.info(f"   📋 Server: {request.server}, Arguments: {request.arguments}")
        logger.info(f"   🔐 Connection ID: {request.connection_id}")
        
        # Auto-discover server if not specified
        server_name = request.server
        if not server_name:
            server_name = await registry.find_tool_server(request.tool)
            if not server_name:
                logger.error(f"   ❌ Tool '{request.tool}' not found on any registered server")
                return MCPResponse(
                    id=request_id,
                    success=False,
                    error=f"Tool '{request.tool}' not found on any registered server",
                )
            logger.info(f"   🔍 Auto-discovered server: {server_name}")

        logger.info(f"   📞 Calling tool {request.tool} on server {server_name}")
        logger.info(f"   📦 Arguments being passed: {request.arguments}")

        # Execute the tool call
        result = await router.call_tool(
            server_name=server_name,
            tool_name=request.tool,
            arguments=request.arguments,
            session_id=request.session_id,
            trace_id=request_id,
            connection_id=request.connection_id,  # Pass connection_id for agent isolation
        )
        
        logger.info(f"   ✅ Tool call successful, result type: {type(result)}")

        execution_time = (datetime.utcnow() - start_time).total_seconds() * 1000

        return MCPResponse(
            id=request_id,
            success=True,
            result=result,
            server=server_name,
            execution_time_ms=execution_time,
        )

    except Exception as e:
        logger.error(f"Tool call failed: {e}")
        execution_time = (datetime.utcnow() - start_time).total_seconds() * 1000
        return MCPResponse(
            id=request_id,
            success=False,
            error=str(e),
            execution_time_ms=execution_time,
        )


@app.post("/api/mcp/batch")
async def batch_call(request: MCPBatchRequest):
    """Execute multiple MCP tool calls, optionally in parallel."""
    results = []

    if request.parallel:
        # Execute all requests in parallel
        tasks = [call_tool(req) for req in request.requests]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        # Convert exceptions to error responses
        results = [
            r if isinstance(r, MCPResponse)
            else MCPResponse(id=str(uuid4()), success=False, error=str(r))
            for r in results
        ]
    else:
        # Execute sequentially
        for req in request.requests:
            result = await call_tool(req)
            results.append(result)

    return {"results": results}


# Resource Access
@app.post("/api/mcp/resource")
async def read_resource(request: MCPResourceRead):
    """Read a resource from an MCP server."""
    request_id = str(uuid4())

    try:
        result = await router.read_resource(
            server_name=request.server,
            uri=request.uri,
            session_id=request.session_id,
        )

        return MCPResponse(
            id=request_id,
            success=True,
            result=result,
            server=request.server,
        )

    except Exception as e:
        logger.error(f"Resource read failed: {e}")
        return MCPResponse(
            id=request_id,
            success=False,
            error=str(e),
        )


@app.get("/api/mcp/resources")
async def list_all_resources():
    """List all available resources across all servers."""
    resources = await registry.list_all_resources()
    return {"resources": resources}


# Health Monitoring
@app.get("/api/mcp/health")
async def check_all_health():
    """Check health of all registered MCP servers."""
    health_status = await router.check_all_health()
    return {"servers": health_status}


@app.get("/api/mcp/servers/{server_name}/health")
async def check_server_health(server_name: str):
    """Check health of a specific MCP server."""
    status = await router.check_server_health(server_name)
    return status


# WebSocket for real-time MCP streaming
@app.websocket("/ws/mcp")
async def mcp_websocket(websocket: WebSocket):
    """WebSocket endpoint for streaming MCP communications."""
    await websocket.accept()
    session_id = str(uuid4())
    logger.info(f"WebSocket connection established: {session_id}")

    try:
        while True:
            data = await websocket.receive_json()

            if data.get("type") == "tool_call":
                request = MCPToolCall(**data.get("payload", {}))
                result = await call_tool(request)
                await websocket.send_json({
                    "type": "tool_result",
                    "payload": result.model_dump(),
                })

            elif data.get("type") == "subscribe":
                # Subscribe to server events
                server_name = data.get("server")
                await websocket.send_json({
                    "type": "subscribed",
                    "server": server_name,
                })

            elif data.get("type") == "ping":
                await websocket.send_json({"type": "pong"})

    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected: {session_id}")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        await websocket.close(code=1011)


# ==================== USER CONNECTION MANAGEMENT ====================

class ConnectionCreate(BaseModel):
    """Create a new MCP connection."""
    server_name: str
    provider_key: str
    nango_connection_id: str
    workspace_id: str | None = None
    enabled_tools: list[str] | None = None
    settings: dict[str, Any] | None = None


class ConnectionUpdate(BaseModel):
    """Update connection settings."""
    enabled_tools: list[str] | None = None
    settings: dict[str, Any] | None = None


class CustomServerCreate(BaseModel):
    """Create a custom MCP server."""
    name: str
    display_name: str
    transport: str  # http, stdio, sse, websocket
    endpoint: str | None = None
    command: str | None = None
    description: str | None = None
    auth_type: str = "none"
    tools: list[dict[str, Any]] | None = None
    workspace_id: str | None = None


@app.get("/api/mcp/connections")
async def list_user_connections(user_id: str, workspace_id: str | None = None):
    """
    List all MCP connections for a user.
    
    SECURITY: Each user can only see their own connections.
    """
    if not user_id:
        raise HTTPException(status_code=400, detail="user_id is required")
    
    connections = await connection_manager.get_user_connections(user_id, workspace_id)
    return {"connections": connections, "count": len(connections)}


@app.get("/api/mcp/connections/{server_name}")
async def get_user_connection(server_name: str, user_id: str, workspace_id: str | None = None):
    """
    Get a specific connection for a user.
    
    SECURITY: Validates user ownership.
    """
    if not user_id:
        raise HTTPException(status_code=400, detail="user_id is required")
    
    connection = await connection_manager.get_connection(user_id, server_name, workspace_id)
    if not connection:
        raise HTTPException(status_code=404, detail=f"No connection found for {server_name}")
    
    return connection


@app.post("/api/mcp/connections")
async def create_user_connection(user_id: str, connection: ConnectionCreate):
    """
    Create or update an MCP connection for a user.
    
    This links the user to a Nango OAuth connection for a specific MCP server.
    """
    if not user_id:
        raise HTTPException(status_code=400, detail="user_id is required")
    
    try:
        result = await connection_manager.create_connection(
            user_id=user_id,
            server_name=connection.server_name,
            provider_key=connection.provider_key,
            nango_connection_id=connection.nango_connection_id,
            workspace_id=connection.workspace_id,
            enabled_tools=connection.enabled_tools,
            settings=connection.settings,
        )
        logger.info(f"✅ Created connection for user {user_id}, server {connection.server_name}")
        return {"success": True, "connection": result}
    except Exception as e:
        logger.error(f"Failed to create connection: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.put("/api/mcp/connections/{server_name}")
async def update_user_connection(
    server_name: str, user_id: str, update: ConnectionUpdate
):
    """Update connection settings (enabled tools, etc.)."""
    if not user_id:
        raise HTTPException(status_code=400, detail="user_id is required")
    
    if update.enabled_tools is not None:
        success = await connection_manager.update_enabled_tools(
            user_id, server_name, update.enabled_tools
        )
        if not success:
            raise HTTPException(status_code=404, detail="Connection not found")
    
    return {"success": True}


@app.delete("/api/mcp/connections/{server_name}")
async def delete_user_connection(server_name: str, user_id: str):
    """Delete a user's connection to an MCP server."""
    if not user_id:
        raise HTTPException(status_code=400, detail="user_id is required")
    
    success = await connection_manager.delete_connection(user_id, server_name)
    if not success:
        raise HTTPException(status_code=404, detail="Connection not found")
    
    logger.info(f"🗑️ Deleted connection for user {user_id}, server {server_name}")
    return {"success": True}


# ==================== CUSTOM MCP SERVERS ====================

@app.get("/api/mcp/custom-servers")
async def list_custom_servers(user_id: str, workspace_id: str | None = None):
    """List custom MCP servers for a user."""
    if not user_id:
        raise HTTPException(status_code=400, detail="user_id is required")
    
    servers = await connection_manager.get_custom_servers(user_id, workspace_id)
    return {"servers": servers, "count": len(servers)}


@app.post("/api/mcp/custom-servers")
async def create_custom_server(user_id: str, server: CustomServerCreate):
    """Create a custom MCP server."""
    if not user_id:
        raise HTTPException(status_code=400, detail="user_id is required")
    
    try:
        result = await connection_manager.create_custom_server(
            owner_id=user_id,
            name=server.name,
            display_name=server.display_name,
            transport=server.transport,
            endpoint=server.endpoint,
            command=server.command,
            description=server.description,
            auth_type=server.auth_type,
            tools=server.tools,
            workspace_id=server.workspace_id,
        )
        logger.info(f"✅ Created custom server '{server.name}' for user {user_id}")
        return {"success": True, "server": result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to create custom server: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/mcp/custom-servers/{server_id}")
async def delete_custom_server(server_id: str, user_id: str):
    """Delete a custom MCP server."""
    if not user_id:
        raise HTTPException(status_code=400, detail="user_id is required")
    
    success = await connection_manager.delete_custom_server(user_id, server_id)
    if not success:
        raise HTTPException(status_code=404, detail="Server not found or not owned by user")
    
    return {"success": True}


# ==================== AVAILABLE SERVERS (for drag-and-drop UI) ====================

@app.get("/api/mcp/available-servers")
async def list_available_servers(user_id: str | None = None, workspace_id: str | None = None):
    """
    List all available MCP servers with user's connection status.
    
    Returns servers organized by tier with connection status for drag-and-drop UI.
    """
    servers_list = await registry.list_servers()
    user_connections = {}
    
    if user_id:
        connections = await connection_manager.get_user_connections(user_id, workspace_id)
        user_connections = {c["server_name"]: c for c in connections}
    
    # Organize servers by tier
    tier1 = []
    tier2 = []
    demo = []
    
    for server in servers_list:
        server_info = {
            "name": server["name"],
            "description": server["description"],
            "tools_count": len(server.get("tools", [])),
            "requires_auth": server.get("metadata", {}).get("requires_auth", False),
            "oauth_provider": server.get("metadata", {}).get("oauth_provider"),
            "is_demo": server.get("metadata", {}).get("hardcoded", False),
            "tier": server.get("metadata", {}).get("tier", "demo"),
            # User's connection status
            "is_connected": server["name"] in user_connections,
            "connection": user_connections.get(server["name"]),
        }
        
        tier = server.get("metadata", {}).get("tier")
        if tier == 1:
            tier1.append(server_info)
        elif tier == 2:
            tier2.append(server_info)
        else:
            demo.append(server_info)
    
    return {
        "tier1": tier1,
        "tier2": tier2,
        "demo": demo,
        "total": len(servers_list),
    }


# ==================== OPEN-SOURCE MCP SERVERS ====================

class OpenSourceServerConnect(BaseModel):
    """Connect to an open-source MCP server."""
    server_name: str
    env_vars: dict[str, str] | None = None  # For connection strings, API keys
    extra_args: list[str] | None = None  # For filesystem paths, etc.


class OpenSourceToolCall(BaseModel):
    """Call a tool on an open-source MCP server."""
    server_name: str
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    env_vars: dict[str, str] | None = None
    extra_args: list[str] | None = None
    timeout: float = 30.0


@app.get("/api/mcp/open-source")
async def list_open_source_servers():
    """
    List all available open-source MCP servers.
    
    These are official/community servers that can be spawned on-demand.
    """
    servers = list_available_open_source_servers()
    return {
        "servers": servers,
        "total": len(servers),
        "official_count": sum(1 for s in servers if s["is_official"]),
    }


@app.get("/api/mcp/open-source/{server_name}")
async def get_open_source_server(server_name: str):
    """Get details of an open-source MCP server."""
    config = get_server_config(server_name)
    if not config:
        raise HTTPException(status_code=404, detail=f"Server {server_name} not found")
    return config


@app.post("/api/mcp/open-source/connect")
async def connect_open_source_server(user_id: str, request: OpenSourceServerConnect):
    """
    Connect to an open-source MCP server.
    
    This spawns a dedicated process for the user if not already running.
    The process is isolated per user for security.
    """
    if not user_id:
        raise HTTPException(status_code=400, detail="user_id is required")
    
    config = get_server_config(request.server_name)
    if not config:
        raise HTTPException(status_code=404, detail=f"Server {request.server_name} not found")
    
    # Validate required auth
    if config.get("requires_auth"):
        auth_type = config.get("auth_type")
        
        if auth_type == "connection_string" and not request.env_vars:
            raise HTTPException(
                status_code=400,
                detail="This server requires a connection string. Provide 'env_vars' with the connection details."
            )
        
        if auth_type == "api_key" and not request.env_vars:
            raise HTTPException(
                status_code=400,
                detail="This server requires an API key. Provide 'env_vars' with the API key."
            )
    
    # Spawn process for user
    proc = await process_manager.get_or_spawn(
        user_id=user_id,
        server_name=request.server_name,
        env_vars=request.env_vars,
        extra_args=request.extra_args,
    )
    
    if not proc:
        raise HTTPException(status_code=500, detail="Failed to start MCP server process")
    
    # List available tools
    tools = await process_manager.list_tools(
        user_id=user_id,
        server_name=request.server_name,
        env_vars=request.env_vars,
        extra_args=request.extra_args,
    )
    
    return {
        "success": True,
        "server_name": request.server_name,
        "process_id": proc.id,
        "pid": proc.process.pid,
        "tools": tools,
    }


@app.post("/api/mcp/open-source/call")
async def call_open_source_tool(user_id: str, request: OpenSourceToolCall):
    """
    Call a tool on an open-source MCP server.
    
    The server process is spawned on-demand if not running.
    """
    if not user_id:
        raise HTTPException(status_code=400, detail="user_id is required")
    
    config = get_server_config(request.server_name)
    if not config:
        raise HTTPException(status_code=404, detail=f"Server {request.server_name} not found")
    
    start_time = datetime.utcnow()
    
    result = await process_manager.call_tool(
        user_id=user_id,
        server_name=request.server_name,
        tool_name=request.tool_name,
        arguments=request.arguments,
        env_vars=request.env_vars,
        extra_args=request.extra_args,
        timeout=request.timeout,
    )
    
    execution_time = (datetime.utcnow() - start_time).total_seconds() * 1000
    
    if "error" in result:
        return MCPResponse(
            id=str(uuid4()),
            success=False,
            error=result["error"],
            server=request.server_name,
            execution_time_ms=execution_time,
        )
    
    return MCPResponse(
        id=str(uuid4()),
        success=True,
        result=result,
        server=request.server_name,
        execution_time_ms=execution_time,
    )


@app.delete("/api/mcp/open-source/{server_name}/disconnect")
async def disconnect_open_source_server(server_name: str, user_id: str):
    """
    Disconnect from an open-source MCP server.
    
    This stops the user's server process.
    """
    if not user_id:
        raise HTTPException(status_code=400, detail="user_id is required")
    
    success = await process_manager.stop_process(user_id, server_name)
    return {"success": success}


@app.get("/api/mcp/open-source/processes")
async def list_running_processes(user_id: str | None = None):
    """List running MCP server processes."""
    processes = process_manager.get_running_processes(user_id)
    return {"processes": processes, "count": len(processes)}


# Startup event
@app.on_event("startup")
async def startup():
    """Initialize the gateway on startup."""
    logger.info("MCP Gateway starting up...")

    # Register default servers from environment
    await registry.load_default_servers()
    
    # Start process manager cleanup loop
    await process_manager.start_cleanup_loop()

    logger.info(f"MCP Gateway ready with {len(registry.servers)} servers")


# Shutdown event
@app.on_event("shutdown")
async def shutdown():
    """Cleanup on shutdown."""
    logger.info("MCP Gateway shutting down...")
    await router.close()
    await process_manager.stop_all()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 8005)))
