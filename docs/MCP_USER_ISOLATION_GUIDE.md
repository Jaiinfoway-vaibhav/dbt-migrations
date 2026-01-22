# MCP User Isolation Guide

## 🚨 Problem Statement

Currently, users can access other users' data through MCP integrations (e.g., Gmail, Slack). This happens because:

1. **Shared connection lookup**: The Nango client searches ALL connections and picks the first match
2. **No user context validation**: Tool calls don't verify the requesting user owns the connection
3. **Missing connection_id flow**: The full `user_id → connection_id → API call` chain isn't enforced

## ✅ Solution: Five-Layer User Isolation

### Layer 1: Agent Identity
Every agent execution must have a traceable identity:

```python
# In agent_factory/src/factory.py
agent_context = {
    "user_id": user_id,              # Clerk user ID
    "session_id": session_id,        # Chat session
    "agent_id": agent_id,            # Unique agent instance
    "workspace_id": workspace_id,    # Multi-tenant isolation
}
```

### Layer 2: User Authentication (Already Exists via Clerk)
Users authenticate via Clerk before any MCP operations.

### Layer 3: User-to-Connection Binding
Each user's OAuth connections are isolated in Nango:

```python
# nango_client.py - Get connection ONLY for specific user
async def get_user_connection(provider: str, user_id: str) -> dict | None:
    """Get OAuth connection for a SPECIFIC user only."""
    connections = await list_connections()
    
    for conn in connections:
        # CRITICAL: Match BOTH provider AND user_id
        if (conn.get("end_user", {}).get("id") == user_id and 
            conn.get("provider_config_key") == provider):
            return conn
    
    return None  # User doesn't have this connection
```

### Layer 4: Connection-Scoped API Calls
All MCP tool calls must include connection_id:

```python
# In MCP Gateway router
async def call_tool(
    server_name: str,
    tool_name: str,
    arguments: dict,
    user_id: str,           # Required
    connection_id: str,     # Required for OAuth tools
):
    # Validate user owns this connection
    if not await validate_user_owns_connection(user_id, connection_id):
        raise PermissionError("User doesn't own this connection")
    
    # Make API call with user's specific connection
    return await execute_tool(server_name, tool_name, arguments, connection_id)
```

### Layer 5: Upstream Service Access
The actual OAuth token used belongs to the specific user.

---

## 🔧 Implementation Changes Required

### 1. Update `nango_client.py`

```python
# Add strict user validation
async def get_connection_credentials(
    provider: str,
    user_id: str,
    connection_id: str | None = None,
) -> dict[str, Any] | None:
    """
    Get OAuth credentials with STRICT user isolation.
    
    SECURITY: Only returns credentials if user_id matches the connection owner.
    """
    if not user_id:
        logger.error("❌ user_id is required for credential lookup")
        return None
    
    # If connection_id provided, validate ownership
    if connection_id:
        connection = await get_connection_by_id(connection_id)
        if connection.get("end_user", {}).get("id") != user_id:
            logger.error(f"❌ User {user_id} doesn't own connection {connection_id}")
            return None
        return await fetch_credentials(connection_id, provider)
    
    # Otherwise, find user's connection for this provider
    user_connection = await get_user_connection(provider, user_id)
    if not user_connection:
        logger.warning(f"No {provider} connection found for user {user_id}")
        return None
    
    return await fetch_credentials(user_connection["connection_id"], provider)
```

### 2. Update MCP Server Tool Handlers

```python
# gmail_server.py - BEFORE (insecure)
@app.tool()
async def list_messages(user_id: str, ...):
    credentials = await get_connection_credentials("google-mail", user_id)
    # Could return wrong user's credentials!

# gmail_server.py - AFTER (secure)
@app.tool()
async def list_messages(user_id: str, connection_id: str, ...):
    # connection_id is now REQUIRED
    credentials = await get_connection_credentials(
        "google-mail", 
        user_id,
        connection_id=connection_id  # Validates ownership
    )
    if not credentials:
        return {"error": "No valid connection found for this user"}
```

### 3. Update MCP Gateway Router

```python
# router.py
async def call_tool(
    server_name: str,
    tool_name: str,
    arguments: dict,
    session_id: str | None = None,
    trace_id: str | None = None,
    connection_id: str | None = None,  # Add this
    user_id: str | None = None,        # Add this
):
    # For OAuth-protected servers, require user_id and connection_id
    server = self.registry.servers.get(server_name)
    if server and server.metadata.get("requires_auth"):
        if not user_id:
            raise ValueError("user_id required for authenticated MCP calls")
        if not connection_id:
            raise ValueError("connection_id required for authenticated MCP calls")
        
        # Inject into arguments
        arguments["user_id"] = user_id
        arguments["connection_id"] = connection_id
```

### 4. Update Agent Factory

```python
# factory.py - When creating MCP tools for an agent
async def _create_mcp_tool_function(self, tool_config: dict, user_id: str, connection_id: str):
    """Create MCP tool with user isolation."""
    
    async def mcp_tool(**kwargs):
        # Always inject user context
        kwargs["user_id"] = user_id
        kwargs["connection_id"] = connection_id
        
        return await self.mcp_gateway.call_tool(
            server_name=tool_config["server"],
            tool_name=tool_config["name"],
            arguments=kwargs,
            user_id=user_id,
            connection_id=connection_id,
        )
    
    return mcp_tool
```

---

## 🧪 Testing User Isolation

### Test Case 1: User A's Gmail doesn't leak to User B

```python
# User A connects Gmail
user_a_connection = await create_connection("google-mail", user_id="user_A")

# User B tries to access Gmail
result = await list_messages(user_id="user_B", connection_id=user_a_connection.id)
# Should return: {"error": "User doesn't own this connection"}
```

### Test Case 2: User without connection gets clear error

```python
result = await list_messages(user_id="user_with_no_gmail")
# Should return: {"error": "No Gmail connection found. Please connect your Gmail account."}
```

---

## 📋 Migration Checklist

- [ ] Update `nango_client.py` with strict user validation
- [ ] Add `connection_id` parameter to all OAuth MCP tools
- [ ] Update MCP Gateway to require `user_id` + `connection_id` for auth tools
- [ ] Update Agent Factory to inject user context
- [ ] Update frontend to pass `connection_id` in MCP calls
- [ ] Add audit logging for credential access
- [ ] Write integration tests for user isolation
- [ ] Deploy and verify in staging

---

## 🔐 Security Considerations

1. **Never share connection_id across users** - It's user-specific
2. **Always validate ownership** before using a connection
3. **Log all credential access** for audit trail
4. **Fail closed** - If validation fails, deny access
5. **Token storage** - Nango handles secure token storage

