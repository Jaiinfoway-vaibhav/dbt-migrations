# Agentic Flow Optimization Plan

## Overview

This document outlines the comprehensive plan to optimize the chat → agent creation → UI flow, focusing on minimizing agent response time and improving user experience with progressive loading indicators.

The plan includes two main optimization areas:
1. **Cache Invalidation for Agent Config**: Replace TTL-based caching with cache invalidation logic
2. **Progressive Loading Indicators**: Implement granular status updates during message processing

---

## Part 1: Cache Invalidation for Agent Config

### Overview

Replace TTL-based caching with cache invalidation logic. Instead of using a time-based expiration (TTL), the agent config cache will be invalidated immediately when agents or their resources are modified.

### Current State

The optimization plan (`docs/chat-agent-flow-optimization.md`) recommends caching agent config in Redis with a 1-hour TTL. This approach has a downside: stale data can persist for up to 1 hour after an agent is updated.

### Proposed Solution

Implement cache invalidation that triggers on:

- Agent creation (all user-specific caches for that agent)
- Agent update (configuration, tools, sub-agents, LLM settings, etc.)
- Agent deletion (cleanup cache entries)

### Implementation Details

#### 1. Cache Key Format

Cache keys follow the pattern: `agent_config:{agent_id}:{user_id}`

When invalidating, we need to handle:

- Single user cache: `agent_config:{agent_id}:{user_id}`
- All users for an agent: Pattern match `agent_config:{agent_id}:*`

#### 2. Cache Invalidation Function

Create a utility function in `services/websocket/src/utils/redis_client.py`:

```python
AGENT_CONFIG_CACHE_PREFIX = "agent_config:"

async def invalidate_agent_config_cache(agent_id: str, user_id: Optional[str] = None) -> int:
    """
    Invalidate agent config cache entries.
    
    Args:
        agent_id: Agent ID to invalidate
        user_id: If provided, invalidate only for this user. Otherwise, invalidate for all users.
    
    Returns:
        Number of keys deleted
    """
    redis = await get_redis_client()
    
    if user_id:
        # Invalidate specific user cache
        key = f"{AGENT_CONFIG_CACHE_PREFIX}{agent_id}:{user_id}"
        deleted = await redis.delete(key)
        return 1 if deleted else 0
    else:
        # Invalidate all user caches for this agent
        pattern = f"{AGENT_CONFIG_CACHE_PREFIX}{agent_id}:*"
        keys = []
        cursor = 0
        
        # Scan all matching keys
        while True:
            cursor, batch = await redis.scan(cursor, match=pattern, count=100)
            keys.extend(batch)
            if cursor == 0:
                break
        
        # Delete all matching keys
        if keys:
            deleted = await redis.delete(*keys)
            return deleted
        return 0
```

#### 3. Update WebSocket Service Cache Implementation

In `services/websocket/src/handlers/chat_handler.py`, modify the agent config fetching to:

```python
async def get_agent_config(agent_id: str, user_id: str) -> Optional[dict]:
    """
    Get agent config from cache or fetch from agent_factory service.
    Cache has no TTL - relies on invalidation for freshness.
    """
    cache_key = f"agent_config:{agent_id}:{user_id}"
    redis = await get_redis_client()
    
    # Try cache first
    cached = await redis.get(cache_key)
    if cached:
        try:
            return json.loads(cached)
        except json.JSONDecodeError:
            logger.warning(f"Failed to parse cached agent config for {agent_id}")
    
    # Fetch from agent_factory
    async with httpx.AsyncClient(timeout=30.0) as client:
        agent_factory_url = f"{AGENT_FACTORY_URL}/api/agents/{agent_id}"
        params = {"user_id": user_id} if user_id else {}
        
        response = await client.get(agent_factory_url, params=params)
        if response.status_code == 404:
            return None
        response.raise_for_status()
        agent_config = response.json()
    
    # Cache indefinitely (no TTL) - relies on invalidation
    await redis.set(cache_key, json.dumps(agent_config))
    return agent_config
```

#### 4. Add Cache Invalidation to Agent Factory Endpoints

Add cache invalidation calls to the following endpoints in `services/agent_factory/src/main.py`:

##### 4.1: Create Agent Direct (`POST /api/agents/create-direct`)

After successful agent creation (around line 1382):

```python
# After store_agent() call
from services.websocket.src.utils.redis_client import invalidate_agent_config_cache
try:
    # Invalidate cache for the user who created the agent
    await invalidate_agent_config_cache(agent_id, user_id)
except Exception as e:
    logger.warning(f"Failed to invalidate cache for agent {agent_id}: {e}")
```

##### 4.2: Create Agent from Workflow (`POST /api/workflows/{workflow_id}/create-agent`)

In `services/agent_factory/src/workflow.py`, in `step6_create_agent()` method after agent is stored (around line 644):

```python
# After store_agent() and store_agent_tools() calls
from services.websocket.src.utils.redis_client import invalidate_agent_config_cache
try:
    await invalidate_agent_config_cache(agent_id, user_id)
except Exception as e:
    logger.warning(f"Failed to invalidate cache for agent {agent_id}: {e}")
```

##### 4.3: Update Agent (`PUT /api/agents/{agent_id}`)

In `services/agent_factory/src/main.py`, after successful update (around line 2212):

```python
# After successful agent update
from services.websocket.src.utils.redis_client import invalidate_agent_config_cache
try:
    # Invalidate cache for the user who updated the agent
    await invalidate_agent_config_cache(agent_id, user_id)
    # Also invalidate for all other users who have access to this agent
    # (optional - can be done via pattern match in invalidate function)
except Exception as e:
    logger.warning(f"Failed to invalidate cache for agent {agent_id}: {e}")
```

##### 4.4: Delete Agent (`DELETE /api/agents/{agent_id}`)

In `services/agent_factory/src/main.py`, after successful deletion (around line 2248):

```python
# After update_agent_status(agent_id, "deleted")
from services.websocket.src.utils.redis_client import invalidate_agent_config_cache
try:
    # Invalidate all user caches for this agent (no user_id = pattern match)
    await invalidate_agent_config_cache(agent_id, user_id=None)
except Exception as e:
    logger.warning(f"Failed to invalidate cache for agent {agent_id}: {e}")
```

#### 5. Cross-Service Communication Consideration

The `invalidate_agent_config_cache` function needs to be accessible from the agent_factory service. Options:

**Option A: Shared Redis Client Module**

- Move `invalidate_agent_config_cache` to a shared location (e.g., `services/intellibooks_db/redis_utils.py`)
- Both services import from the shared module
- Requires ensuring Redis connection configuration is consistent

**Option B: HTTP API Endpoint**

- Add an endpoint in websocket service: `POST /api/cache/invalidate/agent/{agent_id}`
- Agent factory service calls this endpoint after modifications
- Adds network overhead but keeps services decoupled

**Recommendation**: Option A (shared module) for better performance and simplicity, assuming both services share the same Redis instance.

#### 6. Handle Agent Resource Updates

Agent resources (tools, sub-agents) are updated via the `PUT /api/agents/{agent_id}` endpoint, which already updates the agent config. The cache invalidation in step 4.3 covers this case.

However, if tools are updated independently in the future, ensure cache invalidation is triggered there as well.

### Files to Modify

1. `services/websocket/src/utils/redis_client.py`
   - Add `AGENT_CONFIG_CACHE_PREFIX` constant
   - Add `invalidate_agent_config_cache()` function

2. `services/websocket/src/handlers/chat_handler.py`
   - Extract agent config fetching into `get_agent_config()` function
   - Replace HTTP fetch with cache-first logic (no TTL)

3. `services/agent_factory/src/main.py`
   - Add cache invalidation calls in:
     - `create_agent_direct()` (after agent creation)
     - `update_agent()` (after agent update)
     - `delete_agent()` (after agent deletion)

4. `services/agent_factory/src/workflow.py`
   - Add cache invalidation in `step6_create_agent()` (after agent creation)

5. `docs/chat-agent-flow-optimization.md`
   - Update section 1.1 to reflect cache invalidation instead of TTL

### Testing Considerations

1. **Cache Hit**: Verify that cached config is returned on subsequent requests
2. **Cache Invalidation on Create**: Create agent → verify cache is invalidated → fetch config → verify fresh data
3. **Cache Invalidation on Update**: Update agent → verify cache is invalidated → fetch config → verify updated data
4. **Cache Invalidation on Delete**: Delete agent → verify cache is cleared → verify 404 on fetch
5. **Multi-User Cache**: Test that invalidating one user's cache doesn't affect others (if pattern matching is not used)

### Benefits

- **Immediate Consistency**: Cache is invalidated immediately on changes, ensuring fresh data
- **No Stale Data**: Eliminates the risk of serving stale config for up to TTL duration
- **Flexible**: Can invalidate per-user or per-agent as needed
- **No Expiration Overhead**: No need for Redis to manage TTL expiration

### Trade-offs

- **Manual Management**: Requires careful placement of invalidation calls
- **Cross-Service Dependency**: Agent factory needs access to cache invalidation logic (shared module or API call)
- **Pattern Matching Cost**: Invalidating all users for an agent requires Redis SCAN operation (acceptable for low-frequency operations)

---

## Part 2: Progressive Loading Indicators

### Overview

Enhance the chat panel to show progressive loading indicators during message processing, especially for custom agent flows which can take 1.5-4+ seconds.

### Current State

- Basic status updates exist in `smart_handler.py` with `send_status_update()` function
- UI already handles status messages in `WebSocketContext.tsx` and displays them in `MessageList.tsx`
- Status updates are basic: only "processing" status with intent (general_chat, knowledge_query, etc.)
- `chat_handler.py` (custom agents) does NOT send status updates currently
- Loading indicators show generic "Thinking..." or intent-based messages

### Proposed Solution

Implement granular progressive status updates throughout the message processing flow, especially for custom agents, to show users what's happening at each stage.

### Implementation Details

#### 1. Enhanced Status Update Function

Create a more flexible status update function in `services/websocket/src/handlers/chat_handler.py`:

```python
async def send_chat_status_update(
    websocket,
    session_id: str,
    stage: str,
    description: str,
    agent_id: Optional[str] = None,
):
    """Send a detailed status update for chat processing stages."""
    from ..connection_manager import manager
    
    try:
        status_message = {
            "type": "status",
            "session_id": session_id,
            "status": "processing",
            "intent": "general_chat",  # Default for custom agents
            "stage": stage,  # New field: loading_config, creating_agent, executing, generating_response
            "description": description,
            "agent_id": agent_id,  # Optional: include agent_id for custom agents
            "timestamp": datetime.utcnow().isoformat(),
        }
        await manager.send_personal_message(status_message, websocket)
    except Exception as e:
        logger.warning(f"Failed to send status update: {e}")
```

#### 2. Add Status Updates to Chat Handler

In `services/websocket/src/handlers/chat_handler.py`, add status updates at key stages:

**Stage 1: Loading Agent Config (if agent_id provided)**

Around line 306-316:

```python
if agent_id:
    # Send status: Loading agent config
    await send_chat_status_update(
        websocket,
        message.session_id,
        stage="loading_config",
        description=f"Loading agent configuration...",
        agent_id=agent_id,
    )
    
    # Load agent config (with cache)
    agent_config = await get_agent_config(agent_id, message.user_id or "unknown")
```

**Stage 2: Creating Agent Instance (if not cached)**

Around line 411-420:

```python
# Check if agent needs to be created
if cache_key not in _agent_cache:
    # Send status: Creating agent
    await send_chat_status_update(
        websocket,
        message.session_id,
        stage="creating_agent",
        description=f"Creating agent instance...",
        agent_id=agent_id,
    )

agent_data = await _get_or_create_agent(agent_id, message.user_id or "unknown", agent_config)
```

**Stage 3: Executing Agent**

Around line 444-447:

```python
# Send status: Executing agent
await send_chat_status_update(
    websocket,
    message.session_id,
    stage="executing",
    description="Processing your request...",
    agent_id=agent_id,
)

agent_result_dict = await deep_agent.ainvoke({...}, config=config)
```

**Stage 4: Generating Response**

After agent execution, before building response:

```python
# Send status: Generating response
await send_chat_status_update(
    websocket,
    message.session_id,
    stage="generating_response",
    description="Generating response...",
    agent_id=agent_id,
)

# Build response from agent_result_dict
```

#### 3. Update Smart Handler Status Updates

In `services/websocket/src/handlers/smart_handler.py`, enhance `send_status_update()` to support stage field:

```python
async def send_status_update(
    websocket,
    session_id: str,
    status: str,
    intent: MessageIntent,
    stage: Optional[str] = None,
    description: Optional[str] = None,
):
    """Send a status update to the client about what's happening."""
    try:
        status_message = {
            "type": "status",
            "session_id": session_id,
            "status": status,
            "intent": intent.value,
            "description": description or get_intent_description(intent),
            "timestamp": datetime.utcnow().isoformat(),
        }
        if stage:
            status_message["stage"] = stage
        
        await manager.send_personal_message(status_message, websocket)
    except Exception as e:
        logger.warning(f"Failed to send status update: {e}")
```

#### 4. Update UI to Handle Stage-Based Status

In `apps/ui/app/lib/websocket/WebSocketContext.tsx`, update ProcessingStatus interface:

```typescript
interface ProcessingStatus {
  intent: "general_chat" | "knowledge_query" | "hybrid" | "analytics_query";
  description: string;
  stage?: string;  // New: loading_config, creating_agent, executing, generating_response
  agent_id?: string;  // New: for custom agents
}
```

Update status message handler (around line 127-133):

```typescript
if (wsMessage.type === WebSocketMessageType.STATUS) {
  setProcessingStatus({
    intent: (wsMessage.intent as ProcessingStatus["intent"]) || "general_chat",
    description: wsMessage.description || "Processing...",
    stage: wsMessage.stage,  // Include stage if provided
    agent_id: wsMessage.agent_id,  // Include agent_id if provided
  });
  return;
}
```

#### 5. Update Loading Indicator Component

In `apps/ui/app/components/studio/chat/MessageList.tsx`, enhance `getLoadingInfo()` to handle stages:

```typescript
const getLoadingInfo = (processingStatus?: ProcessingStatus | null): { icon: React.ReactNode; text: string; color: string } => {
    if (!processingStatus) {
        return {
            icon: <Sparkles className="w-4 h-4 text-white" />,
            text: "Thinking...",
            color: "from-purple-500 to-purple-600",
        };
    }

    // Handle stage-based descriptions for custom agents
    if (processingStatus.stage) {
        const stageDescriptions: Record<string, string> = {
            loading_config: "Loading agent configuration...",
            creating_agent: "Creating agent instance...",
            executing: "Processing your request...",
            generating_response: "Generating response...",
        };
        
        return {
            icon: <Sparkles className="w-4 h-4 text-white" />,
            text: stageDescriptions[processingStatus.stage] || processingStatus.description || "Processing...",
            color: "from-purple-500 to-purple-600",
        };
    }

    // Fall back to intent-based descriptions
    switch (processingStatus.intent) {
        // ... existing cases
    }
};
```

#### 6. Status Update Stages

Define clear stages for custom agent flow:

1. **`loading_config`**: Loading agent configuration from cache or agent_factory
   - Description: "Loading agent configuration..."
   - Duration: 10-100ms (cache hit) or 50-200ms (cache miss)

2. **`creating_agent`**: Creating agent instance (if not cached)
   - Description: "Creating agent instance..."
   - Duration: 100-500ms (only on first message per agent)

3. **`executing`**: Agent is executing (LLM calls, tool execution)
   - Description: "Processing your request..."
   - Duration: 1000-3000ms (main processing time)

4. **`generating_response`**: Building final response from agent output
   - Description: "Generating response..."
   - Duration: 50-200ms

For non-custom agents (smart_handler), keep existing intent-based status:

- `detecting_intent`: "Analyzing your message..."
- `processing`: Use intent description (e.g., "Searching knowledge base...")

### Files to Modify

1. `services/websocket/src/handlers/chat_handler.py`
   - Add `send_chat_status_update()` function
   - Add status updates at key stages (loading config, creating agent, executing, generating response)

2. `services/websocket/src/handlers/smart_handler.py`
   - Enhance `send_status_update()` to support optional `stage` and custom `description` parameters

3. `apps/ui/app/lib/websocket/WebSocketContext.tsx`
   - Update `ProcessingStatus` interface to include `stage` and `agent_id`
   - Update status message handler to extract stage and agent_id

4. `apps/ui/app/components/studio/chat/MessageList.tsx`
   - Enhance `getLoadingInfo()` to handle stage-based descriptions
   - Add stage descriptions mapping

### Benefits

- **Better UX**: Users see what's happening during long waits (1.5-4+ seconds)
- **Reduced Perceived Latency**: Progressive updates make waiting feel shorter
- **Transparency**: Users understand why responses take time
- **Debugging**: Easier to identify bottlenecks in production

### Trade-offs

- **Message Overhead**: Additional WebSocket messages (minimal impact)
- **Code Complexity**: More status update calls to maintain
- **Timing**: Need to ensure status updates don't slow down processing

### Testing Considerations

1. Verify status updates appear in correct order during custom agent flow
2. Verify status updates clear when response arrives
3. Verify status updates work for cached and non-cached agents
4. Verify status updates don't interfere with HIL approval flow
5. Test error scenarios: status should clear on error

---

## Implementation Order

### Phase 1: Cache Invalidation (Priority: High)

1. Add `invalidate_agent_config_cache()` function to `redis_client.py`
2. Refactor `chat_handler.py` to use cache-first agent config fetching
3. Add cache invalidation calls in agent factory endpoints (create, update, delete)
4. Test cache invalidation flow

### Phase 2: Progressive Loading Indicators (Priority: Medium)

1. Add `send_chat_status_update()` function to `chat_handler.py`
2. Add status updates at key stages in `chat_handler.py`
3. Enhance `send_status_update()` in `smart_handler.py`
4. Update UI components to handle stage-based status
5. Test progressive loading indicators

---

## Expected Impact

### Cache Invalidation

- **Eliminate Network Latency**: 10-100ms saved per message (when cache hit)
- **Immediate Consistency**: No stale data after agent updates
- **Better Performance**: Faster agent config retrieval

### Progressive Loading Indicators

- **Improved UX**: Users see progress during 1.5-4+ second waits
- **Reduced Perceived Latency**: Progressive updates make waiting feel 30-50% shorter
- **Better Transparency**: Users understand what's happening

---

## Notes

- Both optimizations can be implemented independently
- Cache invalidation should be implemented first as it provides immediate performance benefits
- Progressive loading indicators improve UX but don't reduce actual latency
- Consider adding metrics/logging to track cache hit rates and status update frequency
