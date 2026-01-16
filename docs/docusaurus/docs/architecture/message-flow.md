---
sidebar_position: 4
---

# Message Flow Architecture

Complete documentation of the message journey from UI to backend and back, including agent-based message separation, knowledge base integration, and custom agent handling.

## Overview

The message flow in Intellibooks Studio follows a sophisticated routing system that automatically detects user intent and routes messages to appropriate agents. Messages are isolated by agent ID, enabling multiple concurrent conversations with different specialized agents.

## Message Flow Diagram

```mermaid
sequenceDiagram
    participant User
    participant UI
    participant WS as WebSocket Service
    participant SH as Smart Handler
    participant CH as Chat Handler
    participant Agent as Agent (Chat/Research/Analytics)
    participant RAG as RAG Service
    participant DB as Database
    participant Factory as Agent Factory

    User->>UI: Type message
    UI->>UI: Store in chatMessagesByAgent[agentId]
    UI->>WS: WebSocket message {content, agent_id, session_id}
    
    WS->>WS: Validate session permissions
    WS->>WS: Broadcast to other users
    
    alt Custom Agent (agent_id in metadata)
        WS->>CH: handle_chat_message()
        CH->>Factory: Get agent config
        Factory-->>CH: Agent configuration
        CH->>CH: Get/create agent instance (cached)
        CH->>Agent: Invoke deep_agent
        Agent->>Agent: Execute with tools
        alt HIL Approval Needed
            Agent->>WS: Send approval request
            WS->>UI: Approval notification
            UI->>User: Show approval UI
            User->>WS: Approval decision
            WS->>Agent: Resume with decision
        end
        Agent-->>CH: Response with sources
    else Default Routing (no agent_id)
        WS->>SH: handle_smart_message()
        SH->>SH: Detect intent (LLM/regex)
        SH->>SH: Send status update to UI
        
        alt Intent: GENERAL_CHAT
            SH->>Agent: ChatAgent (no RAG)
        else Intent: KNOWLEDGE_QUERY
            SH->>Agent: ResearchAgent
            Agent->>RAG: knowledge_search(query, filters)
            RAG->>RAG: Vector search with session_id filter
            RAG-->>Agent: Relevant chunks + sources
        else Intent: INTELLIGENCE_QUERY
            SH->>Agent: IntelligenceQueryAgent (stored data)
        else Intent: ANALYTICS_QUERY
            SH->>Agent: AnalyticsAgent (database)
        end
        
        Agent-->>SH: Response with metadata
    end
    
    SH/CH->>DB: Persist user message (with agent_id)
    SH/CH->>DB: Persist assistant response (with agent_id)
    
    SH/CH->>WS: ChatResponse
    WS->>UI: WebSocket response
    UI->>UI: Update chatMessagesByAgent[agentId]
    UI->>User: Display response
```

## UI Layer - Message Separation

### Message Storage

**Location**: `apps/ui/app/lib/store/slices/studioAgentsSlice.ts`

Messages are stored per agent in a dictionary structure:

```typescript
chatMessagesByAgent: {
  [agentId: string]: ChatMessage[];  // 'none' for default routing
}
```

**Key Points**:
- Each agent has isolated message history
- Agent ID `'none'` is used for default routing (no specific agent selected)
- Messages include `id`, `role`, `content`, `timestamp`, `sources`, `metadata`

### Message Sending

**Location**: `apps/ui/app/components/studio/ChatPanel.tsx`

When a user sends a message:

1. **Agent ID Detection**: If `selectedAgentId` exists, it's included in metadata
2. **WebSocket Send**: Message sent via `wsContext.sendMessage(content, sessionId, metadata)`
3. **Optimistic Update**: User message added to local state immediately

```typescript
const metadata = selectedAgentId ? { agent_id: selectedAgentId } : undefined;
wsContext.sendMessage(trimmedInput, sessionId, metadata);
```

**WebSocket Context** (`apps/ui/app/lib/websocket/WebSocketContext.tsx`):
- Creates message with `message_id`, `content`, `metadata` (includes `agent_id` if provided)
- Sends: `{ type: "message", content, session_id, message_id, metadata }`
- Handles response deduplication and timestamp ordering

## Backend Entry Point - WebSocket Handler

### WebSocket Endpoint

**Location**: `services/websocket/src/main.py`

**Endpoint**: `/ws/chat/{session_id}`

**Connection Flow**:
1. WebSocket connection established with `session_id` and `user_id` (from query params)
2. **Permission Check**: Validates user access to session
   - Public sessions allowed without user_id
   - Private sessions require valid user permissions
3. Connection registered with `ConnectionManager`
4. Welcome message sent to client

**Message Reception** (lines 892-978):
```python
# Receive message from client
data = await websocket.receive_text()
message_data = json.loads(data)

# Extract agent_id from metadata if present
agent_id = message_data.get("metadata", {}).get("agent_id")

# Broadcast user message to other users in session
await manager.broadcast_to_session(user_message, session_id, exclude=websocket)

# Route to handler
if message_type in ("message", "research", "smart"):
    response = await handle_smart_message(websocket, message_data, session_id)
```

## Smart Handler - Intent Detection and Routing

### Entry Point

**Location**: `services/websocket/src/handlers/smart_handler.py`

**Function**: `handle_smart_message(websocket, message_data, session_id)`

### Routing Logic

#### 1. Agent ID Check (Lines 886-894)

```python
# Check if a specific agent is requested
agent_id = chat_message.metadata.get("agent_id") if chat_message.metadata else None
if agent_id:
    logger.info(f"🎯 Agent ID detected: {agent_id}. Routing to chat_handler.")
    from .chat_handler import handle_chat_message
    return await handle_chat_message(websocket, message_data, session_id)
```

If `agent_id` is present in metadata, the message is routed directly to `chat_handler` for custom agent execution.

#### 2. Message Persistence (Lines 896-909)

User messages are persisted to the database with `agent_id` for message isolation:

```python
await persist_message(
    session_id=session_id,
    message_id=user_message_id,
    role="user",
    content=chat_message.content,
    agent_id=agent_id,  # None for default routing
    user_id=chat_message.user_id,
)
```

#### 3. Intent Detection

**Function**: `detect_intent(message: str) -> Tuple[MessageIntent, float]`

**Process**:
1. **LLM-Based Classification** (primary):
   - Uses structured output LLM to classify message intent
   - Intents: `GENERAL_CHAT`, `KNOWLEDGE_QUERY`, `INTELLIGENCE_QUERY`, `ANALYTICS_QUERY`, `HYBRID`
   - Returns confidence score (0.0-1.0)

2. **Regex Fallback** (if LLM unavailable):
   - Simple pattern matching for basic cases
   - Defaults to `INTELLIGENCE_QUERY` or `KNOWLEDGE_QUERY`

**Intent Descriptions**:
- **GENERAL_CHAT**: Simple greetings, follow-ups about current conversation
- **INTELLIGENCE_QUERY**: Questions about stored Daily Briefing data (fast path)
- **KNOWLEDGE_QUERY**: Questions requiring document search or live API calls
- **ANALYTICS_QUERY**: Database queries and data analysis
- **HYBRID**: Complex queries requiring multiple approaches

#### 4. Status Updates

Status updates are sent to the client during processing:

```python
await send_status_update(websocket, session_id, "processing", intent)
# Sends: { type: "status", status: "processing", intent: "knowledge_query", description: "Connecting to tools..." }
```

#### 5. Agent Routing

**Function**: `process_smart_message(chat_message, websocket)`

Routes to appropriate agent based on detected intent:

| Intent | Agent | Description |
|--------|-------|-------------|
| `GENERAL_CHAT` | `ChatAgent` | General conversation, no RAG |
| `INTELLIGENCE_QUERY` | `IntelligenceQueryAgent` | Stored Daily Briefing data (fast) |
| `KNOWLEDGE_QUERY` | `ResearchAgent` | RAG + MCP tools (live search) |
| `ANALYTICS_QUERY` | `AnalyticsAgent` | Database queries |
| `HYBRID` | Intelligence → Research → Chat | Fallback chain |

#### 6. Response Persistence

Assistant responses are persisted with full metadata:

```python
await persist_message(
    session_id=session_id,
    message_id=response.message_id,
    role="assistant",
    content=response.content,
    agent_id=final_agent_id,  # From response metadata
    sources=sources,
    intent=intent,
    intent_confidence=confidence,
    rag_used=rag_used,
    processing_time_ms=processing_time_ms,
    metadata=response.metadata,
)
```

## Custom Agent Handler - Agent Factory Integration

### Entry Point

**Location**: `services/websocket/src/handlers/chat_handler.py`

**Function**: `handle_chat_message(websocket, message_data, session_id)`

### Agent Retrieval

**Function**: `_get_or_create_agent(agent_id: str, user_id: str, agent_config: dict)`

**Caching Strategy**:
- Cache key: `(agent_id, user_id)` tuple
- If cached → reuses agent instance (maintains state/checkpointer)
- If not cached → creates via `DeepAgentFactory.create_agent(agent_config, user_id)`

**Agent Config Source**:
1. Agent Factory service API
2. MLflow registry (if enabled)
3. Database storage

**Code Flow**:
```python
cache_key = (agent_id, user_id or "unknown")

async with _agent_cache_lock:
    if cache_key in _agent_cache:
        # Reuse cached agent
        return _agent_cache[cache_key]
    
    # Create new agent
    factory = DeepAgentFactory()
    creation_result = await factory.create_agent(agent_config, user_id)
    
    # Cache for future use
    _agent_cache[cache_key] = {
        "deep_agent": creation_result["deep_agent"],
        "checkpointer": creation_result.get("checkpointer"),
    }
```

### Agent Execution

**Process**:
1. Invokes `deep_agent.ainvoke()` with user message
2. Uses checkpointer for state management (enables HIL support)
3. Handles interrupts for approval requests

**HIL (Human-in-the-Loop) Flow**:
```python
# Agent execution may interrupt for approval
agent_result = await deep_agent.ainvoke({
    "messages": [{"role": "user", "content": message}]
}, config={"configurable": {"thread_id": session_id}})

# If interrupted, approval request sent to UI
if approval_needed:
    await send_approval_request(websocket, approval_id, tool_name, tool_arguments)
    # Wait for user decision
    decision = await wait_for_approval(approval_id)
    
    # Resume with decision
    resume_command = Command(resume={"decisions": [decision]})
    agent_result = await deep_agent.ainvoke(resume_command, config=config)
```

### Response Processing

Extracts response from agent result:
- Response text
- Tool calls and results
- Sources and citations
- Metadata (agent_id, intent, etc.)

## Knowledge Base / RAG Flow

### Research Agent Tools

**Location**: `services/agents/src/agents/research_agent.py`

**Available Tools**:
- `knowledge_search(query, top_k, filters)` → calls RAG service API
- `query_knowledge_base(question)` → wrapper around `knowledge_search()`
- `search_vector_store()` → direct vector search
- MCP tools: Gmail, Slack, GitHub, Drive, Zoom, ClickUp, etc.

### RAG Service Integration

**Function**: `knowledge_search(query, top_k, filters)` (lines 69-253)

**Flow**:
1. **API Call** to RAG Service:
   ```python
   response = client.post(
       f"{RAG_SERVICE_URL}/api/rag/query",
       json={
           "query": query,
           "top_k": top_k,
           "filters": filters,  # Includes session_id, agent_id
           "skip_llm": True,  # Research agent handles LLM synthesis
           "agent_id": agent_id,  # For isolated collections
       }
   )
   ```

2. **RAG Service Processing** (`services/rag/src/api/main.py`):
   - Uses `SemanticRetriever` to search vector store
   - Filters by `session_id` and `agent_id` if provided
   - Returns chunks with metadata, scores, previews

3. **Response Format**:
   ```python
   {
       "answer": "Synthesized answer text",
       "sources": [
           {
               "transcript_id": "doc-123",
               "score": 0.85,
               "preview": "Relevant text excerpt...",
               "metadata": {...}
           }
       ],
       "confidence": 0.82,
       "retrieval_stats": {...}
   }
   ```

### Session Isolation

**Session-Scoped Wrappers** (lines 1642-1674):

Research agent creates session-scoped wrapper functions that automatically add `session_id` to filters:

```python
def session_knowledge_search(query: str, top_k: int = 5, filters: Optional[Dict] = None):
    if filters is None:
        filters = {}
    # Automatically add session_id filter
    if self.session_id and self.session_id != "default":
        filters["session_id"] = self.session_id
    return knowledge_search(query, top_k=top_k, filters=filters)
```

**Benefits**:
- Ensures only documents from current session are retrieved
- Agent-specific isolation via `agent_id` filter
- Prevents cross-session data leakage

## Agent Factory - Custom Agent Creation

### Agent Creation Flow

**Location**: `services/agent_factory/src/factory.py`

**Process**:
1. **User Creates Agent** in UI with:
   - System prompt
   - Selected tools (MCP tools)
   - Sub-agents
   - Metadata (domain, description, etc.)

2. **Agent Factory Receives Config**:
   - Validates and processes configuration
   - Creates LangGraph agent with tools
   - Registers in MLflow (if enabled)
   - Returns `agent_id` and config

3. **Agent Storage**:
   - Saved to database/MLflow
   - Config includes: `tools`, `system_prompt`, `sub_agents`, `metadata`

4. **Agent Invocation**:
   - `chat_handler` fetches config from Agent Factory or MLflow
   - Creates agent instance (cached per `(agent_id, user_id)`)
   - Executes with user message

## Response Flow Back to UI

### WebSocket Response

**Response Structure**:
```python
ChatResponse(
    type="message",
    content="Response text",
    role="assistant",
    message_id="msg-123",
    session_id="session-456",
    timestamp=datetime.utcnow(),
    metadata={
        "agent_id": "agent-789",
        "sources": [...],
        "intent": "knowledge_query",
        "rag_used": True,
        "suggested_followups": [...],
    }
)
```

### Broadcasting

1. **Sent to Sender**: `manager.send_personal_message(response, websocket)`
2. **Broadcasted to Others**: `manager.broadcast_to_session(response, session_id, exclude=websocket)`

### UI Reception

**Location**: `apps/ui/app/lib/websocket/WebSocketContext.tsx`

**Function**: `handleMessage(wsMessage: WebSocketMessage)`

**Process**:
1. Receives WebSocket message
2. **Deduplication**: Checks by `message_id` to prevent duplicates
3. **Timestamp Ordering**: Ensures assistant messages appear after user messages
4. Adds to messages state
5. Updates processing status
6. Sorts by timestamp (chronological order)

### Message Display

**Filtering**:
- Messages filtered by `agentId` in `studioAgentsSlice`
- Each agent has isolated message history
- Sources and citations displayed if present

## Key Backend Organization Points

### Message Isolation

- Messages stored with `agent_id` in `chat_messages` table
- Queries can filter by `agent_id` for agent-specific history
- Default routing (no agent) uses `agent_id = NULL`

**Database Schema**:
```sql
CREATE TABLE chat_messages (
    id SERIAL PRIMARY KEY,
    message_id VARCHAR(255) UNIQUE,
    session_id INTEGER REFERENCES chat_sessions(id),
    agent_id VARCHAR(255),  -- NULL for default routing
    user_id VARCHAR(255),
    role VARCHAR(50),
    content TEXT,
    sources JSONB,
    intent VARCHAR(100),
    rag_used BOOLEAN,
    metadata JSONB,
    created_at TIMESTAMP DEFAULT NOW()
);
```

### Agent Caching

- Agents cached per `(agent_id, user_id)` tuple
- Maintains state across messages (checkpointer)
- Enables HIL approval/resume flow
- Cache lifetime: Until service restart or explicit eviction

### Knowledge Base Isolation

- RAG queries filtered by `session_id` (session isolation)
- Optional `agent_id` filter for agent-specific collections
- Research agent uses session-scoped wrappers
- Prevents cross-session/agent data leakage

### Intent-Based Routing

- Smart handler auto-detects message intent
- Routes to appropriate agent (chat/research/analytics/intelligence)
- Fallback chain: intelligence → research → chat
- Status updates sent to client during processing

## File Reference

### Core Message Flow
- `services/websocket/src/main.py` - WebSocket entry point
- `services/websocket/src/handlers/smart_handler.py` - Intent detection and routing
- `services/websocket/src/handlers/chat_handler.py` - Custom agent handling

### Agent Implementation
- `services/agents/src/agents/research_agent.py` - RAG integration
- `services/agents/src/agents/chat_agent.py` - General chat
- `services/agents/src/agents/analytics_agent.py` - Database queries
- `services/agents/src/agents/intelligence_query_agent.py` - Stored data queries

### Knowledge Base
- `services/rag/src/api/main.py` - RAG service API
- `services/rag/src/rag_pipeline.py` - Document ingestion
- `services/agents/src/agents/research_agent.py` - `knowledge_search()` function

### Agent Factory
- `services/agent_factory/src/factory.py` - Agent creation
- `services/agent_factory/src/storage.py` - Agent persistence

### Database
- `services/intellibooks_db/database/repositories/message_repo.py` - Message persistence
- `services/intellibooks_db/database/repositories/session_repo.py` - Session management

### UI Components
- `apps/ui/app/lib/store/slices/studioAgentsSlice.ts` - Message state management
- `apps/ui/app/components/studio/ChatPanel.tsx` - Message sending
- `apps/ui/app/lib/websocket/WebSocketContext.tsx` - WebSocket connection and message handling

## See Also

- [Agent Creation](./agent-creation) - How custom agents are created
- [WebSocket API](../api/websocket) - WebSocket API documentation
- [RAG Service API](../api/rag-service) - Knowledge base API
- [System Architecture](./overview) - Overall system architecture
