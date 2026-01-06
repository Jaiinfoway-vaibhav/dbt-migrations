# Human-in-the-Loop (HIL) Technical Documentation

## Table of Contents
1. [Overview](#overview)
2. [Architecture](#architecture)
3. [How It Works](#how-it-works)
4. [Configuration](#configuration)
5. [Database Schema](#database-schema)
6. [Backend Implementation](#backend-implementation)
7. [Frontend Implementation](#frontend-implementation)
8. [WebSocket Protocol](#websocket-protocol)
9. [API Reference](#api-reference)
10. [Usage Examples](#usage-examples)
11. [Future Enhancements](#future-enhancements)
12. [Troubleshooting](#troubleshooting)

---

## Overview

Human-in-the-Loop (HIL) is an optional feature for dynamic agents that intercepts critical tool calls before execution, requests user approval via inline UI components, and resumes agent execution based on the user's decision. This feature provides an additional layer of control and safety for agents performing sensitive or destructive operations.

### Key Features

- **Real-time Approval Requests**: Uses WebSocket for instant approval notifications (no polling)
- **Configurable Critical Tools**: Per-agent configuration of which tools require approval
- **Timeout Handling**: Automatic rejection after configurable timeout period
- **Inline UI**: Seamless approval interface integrated into chat flow
- **Session Context**: Proper isolation of approval requests per session
- **Token Optimization**: Only gathers approval metadata when HIL is enabled

### Use Cases

- **Database Operations**: Require approval before executing SQL queries that modify data
- **Email/SMS Sending**: Approve before sending messages to external recipients
- **File Operations**: Approve before deleting or modifying critical files
- **Task Management**: Approve before creating, updating, or deleting tasks
- **Any Destructive Action**: Configure any tool as critical for approval

---

## Architecture

### High-Level Flow

```mermaid
sequenceDiagram
    participant User
    participant UI
    participant WebSocket
    participant ChatHandler
    participant AgentFactory
    participant DeepAgent
    participant ToolWrapper
    participant HILStore
    participant Database

    User->>UI: Sends message to agent
    UI->>WebSocket: Send message (agent_id, enable_hil=true)
    WebSocket->>ChatHandler: Process message
    ChatHandler->>AgentFactory: Load agent config
    AgentFactory->>DeepAgent: Execute with HIL wrapper
    DeepAgent->>ToolWrapper: Attempts critical tool call
    ToolWrapper->>ToolWrapper: Check if tool requires approval
    ToolWrapper->>HILStore: Create pending approval
    HILStore->>Database: Store approval record
    ToolWrapper->>WebSocket: Send approval request
    WebSocket->>UI: Display inline approval UI
    User->>UI: Approve/Reject action
    UI->>WebSocket: Send approval decision
    WebSocket->>HILStore: Update approval status
    HILStore->>Database: Update approval record
    HILStore->>ToolWrapper: Signal approval event
    ToolWrapper->>DeepAgent: Return tool result (or rejection)
    DeepAgent->>ChatHandler: Return final response
    ChatHandler->>WebSocket: Send response
    WebSocket->>UI: Display response
```

### Component Overview

1. **Database Layer**: `hil_approvals` table stores approval requests and status
2. **HIL Store**: Python module (`hil_store.py`) manages approval CRUD operations
3. **Tool Wrapper**: Wraps critical tools to intercept calls and request approval
4. **WebSocket Service**: Handles approval request/response messages
5. **Frontend Components**: `ApprovalRequest` component for inline approval UI
6. **Agent Factory**: Integrates HIL config into agent creation and execution

---

## How It Works

### 1. Agent Creation with HIL

When creating an agent, users can:
- Enable HIL via toggle switch
- Select which tools require approval (critical tools)
- Configure timeout period (default: 5 minutes)

This configuration is stored in the agent's metadata:
```json
{
  "enable_hil": true,
  "critical_tools": ["execute_sql_query", "send_email", "delete_file"],
  "hil_timeout_seconds": 300
}
```

### 2. Tool Execution Flow

When an agent with HIL enabled calls a critical tool:

1. **Interception**: The tool wrapper intercepts the call before execution
2. **Approval Creation**: Creates an approval record in the database
3. **WebSocket Notification**: Sends approval request to UI via WebSocket
4. **User Decision**: User sees inline approval UI with tool details
5. **Approval/Rejection**: User approves or rejects the action
6. **Execution Resume**: Tool wrapper checks approval status and either:
   - Executes the tool (if approved)
   - Returns rejection message (if rejected or timed out)

### 3. Session Context

The tool wrapper retrieves `session_id` from:
1. Tool function kwargs (`session_id` or `sessionId`)
2. Context variables (set during agent execution)
3. Agent input dictionary (`session_id` field)

This ensures approval requests are properly associated with the correct chat session.

---

## Configuration

### Agent Creation

HIL configuration is set during agent creation in the UI:

**AgentBasicForm Component:**
- Toggle: `enableHIL` (boolean)
- Critical Tools: Multi-select checkboxes for available tools
- Timeout: Number input for timeout in seconds (default: 300)

**Available Critical Tools (Default List):**
- `execute_sql_query` - Database operations
- `send_email` - Email sending
- `send_gmail_message` - Gmail integration
- `delete_file` - File deletion
- `write_file` - File writing
- `create_task` - Task creation
- `update_task` - Task updates
- `delete_task` - Task deletion

**Custom Tools:**
Users can configure any tool as critical by adding it to the `critical_tools` array.

### Backend Configuration

HIL settings are stored in agent metadata:

```python
{
    "enable_hil": bool,
    "critical_tools": List[str],  # e.g., ["execute_sql_query", "send_email"]
    "hil_timeout_seconds": int    # Default: 300 (5 minutes)
}
```

---

## Database Schema

### `hil_approvals` Table

```sql
CREATE TABLE hil_approvals (
    approval_id VARCHAR(255) PRIMARY KEY,
    agent_id VARCHAR(255) REFERENCES dynamic_agents(agent_id) ON DELETE CASCADE,
    user_id VARCHAR(255) NOT NULL,
    session_id VARCHAR(255) NOT NULL,
    tool_name VARCHAR(255) NOT NULL,
    tool_arguments JSONB NOT NULL DEFAULT '{}',
    status VARCHAR(50) NOT NULL DEFAULT 'pending',  -- pending, approved, rejected, timeout
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    responded_at TIMESTAMP,
    timeout_seconds INTEGER DEFAULT 300,
    expires_at TIMESTAMP,
    metadata JSONB DEFAULT '{}',
    response_metadata JSONB DEFAULT '{}'
);
```

### Indexes

- `idx_hil_approvals_agent_id` - Fast lookup by agent
- `idx_hil_approvals_user_id` - Fast lookup by user
- `idx_hil_approvals_session_id` - Fast lookup by session
- `idx_hil_approvals_status` - Fast lookup by status
- `idx_hil_approvals_expires_at` - Fast cleanup of expired approvals

### Status Values

- `pending`: Approval request created, awaiting user decision
- `approved`: User approved the action
- `rejected`: User rejected the action
- `timeout`: Approval request expired without response

---

## Backend Implementation

### File Structure

```
services/
├── agent-factory/
│   └── src/
│       ├── hil_store.py          # Approval CRUD operations
│       ├── factory.py            # Tool wrapper implementation
│       ├── models.py             # HIL config in agent models
│       ├── storage.py            # Store HIL config in metadata
│       └── main.py               # API endpoints
└── websocket/
    └── src/
        ├── handlers/
        │   ├── chat_handler.py   # Agent execution with HIL
        │   └── approval_handler.py # Approval request/response handling
        ├── models/
        │   └── messages.py       # Approval message types
        └── main.py               # WebSocket and REST endpoints
```

### Key Components

#### 1. HIL Store (`hil_store.py`)

Manages approval lifecycle:

```python
# Create approval request
approval_id = await create_approval(
    agent_id="agent-123",
    user_id="user-456",
    session_id="session-789",
    tool_name="execute_sql_query",
    tool_arguments={"query": "DELETE FROM users"},
    timeout_seconds=300
)

# Wait for approval (WebSocket-based, no polling)
approval = await wait_for_approval(
    approval_id=approval_id,
    timeout_seconds=300,
    session_id="session-789"
)

# Update approval status
await update_approval(
    approval_id=approval_id,
    status="approved",
    user_id="user-456"
)
```

**Key Features:**
- Uses `asyncio.Event` for WebSocket-based waiting (no polling)
- Automatic timeout handling
- Thread-safe event management
- Status caching for performance

#### 2. Tool Wrapper (`factory.py`)

Wraps critical tools with HIL interception:

```python
def _wrap_tool_with_hil(
    tool_func: Any,
    tool_name: str,
    agent_id: Optional[str],
    user_id: str,
    hil_config: Optional[Dict[str, Any]],
) -> Any:
    """
    Wraps tool to intercept and request approval if needed.
    Returns wrapped function that handles approval flow.
    """
```

**Wrapper Behavior:**
- Checks if HIL is enabled and tool is critical
- Creates approval request before execution
- Sends notification via WebSocket
- Waits for user decision (with timeout)
- Executes tool if approved, returns rejection message if rejected

#### 3. Agent Factory Integration

HIL config is extracted from agent metadata and passed to tool builders:

```python
# Extract HIL config from agent metadata
hil_config = {
    "enable_hil": metadata.get("enable_hil", False),
    "critical_tools": metadata.get("critical_tools", []),
    "hil_timeout_seconds": metadata.get("hil_timeout_seconds", 300),
}

# Build tools with HIL wrapper
tools = await self._build_tools_list(
    tools_config, 
    user_id, 
    agent_id, 
    hil_config  # Pass HIL config
)
```

---

## Frontend Implementation

### Component Structure

```
apps/ui/app/components/studio/
├── components/
│   ├── AgentBasicForm.tsx        # HIL toggle and critical tools selector
│   ├── AgentBuilderConfigPanel.tsx # HIL state management
│   └── CreateAgentButton.tsx    # Include HIL in agent creation
└── chat/
    ├── ApprovalRequest.tsx       # Inline approval UI component
    └── MessageList.tsx           # Integration of approval requests
```

### Key Components

#### 1. ApprovalRequest Component

Displays inline approval UI with:
- Tool name and description
- Tool arguments (formatted JSON)
- Countdown timer
- Approve/Reject buttons
- Optional reason input for rejection

**Props:**
```typescript
interface ApprovalRequestProps {
    approvalId: string;
    agentId: string;
    toolName: string;
    toolArguments: Record<string, any>;
    expiresAt: string;
    timeoutSeconds: number;
    metadata?: Record<string, any>;
    onApprove: (approvalId: string, reason?: string) => void;
    onReject: (approvalId: string, reason?: string) => void;
}
```

#### 2. WebSocket Context Integration

Handles `approval_request` messages:

```typescript
// In WebSocketContext.tsx
if (wsMessage.type === "approval_request") {
    const approvalMessage: Message = {
        id: `approval-${approvalMsg.approval_id}`,
        role: "assistant",
        content: `Action requires approval: ${approvalMsg.tool_name}`,
        approvalRequest: {
            approval_id: approvalMsg.approval_id,
            agent_id: approvalMsg.agent_id,
            tool_name: approvalMsg.tool_name,
            tool_arguments: approvalMsg.tool_arguments,
            expires_at: approvalMsg.expires_at,
            timeout_seconds: approvalMsg.timeout_seconds,
        },
    };
    setMessages((prev) => [...prev, approvalMessage]);
}
```

#### 3. MessageList Integration

Renders approval requests inline:

```typescript
// In MessageList.tsx
if (message.approvalRequest) {
    return (
        <ApprovalRequest
            approvalId={message.approvalRequest.approval_id}
            agentId={message.approvalRequest.agent_id}
            toolName={message.approvalRequest.tool_name}
            toolArguments={message.approvalRequest.tool_arguments}
            expiresAt={message.approvalRequest.expires_at}
            timeoutSeconds={message.approvalRequest.timeout_seconds}
            onApprove={handleApprove}
            onReject={handleReject}
        />
    );
}
```

---

## WebSocket Protocol

### Message Types

#### Approval Request Message

Sent from backend to frontend when a critical tool is called:

```json
{
    "type": "approval_request",
    "approval_id": "uuid-here",
    "agent_id": "agent-123",
    "tool_name": "execute_sql_query",
    "tool_arguments": {
        "query": "DELETE FROM users WHERE id = 1"
    },
    "session_id": "session-789",
    "expires_at": "2024-01-01T12:05:00Z",
    "timeout_seconds": 300,
    "metadata": {
        "tool_description": "Execute SQL query on database"
    },
    "timestamp": "2024-01-01T12:00:00Z"
}
```

#### Approval Response Message

Sent from frontend to backend when user makes a decision:

```json
{
    "type": "approval_response",
    "approval_id": "uuid-here",
    "decision": "approved",  // or "rejected"
    "reason": "Optional reason text",
    "session_id": "session-789"
}
```

### WebSocket Endpoint

**Connection:**
```
ws://localhost:8004/ws/chat/{session_id}?user_id={user_id}
```

**Message Handling:**
- Backend sends `approval_request` messages to all connections in the session
- Frontend sends `approval_response` messages via WebSocket
- Backend processes response and signals waiting tool wrapper

---

## API Reference

### REST Endpoints

#### Approve Action

```http
POST /api/approvals/{approval_id}/approve
Content-Type: application/json
X-User-Id: {user_id}

{
    "reason": "Optional approval reason"
}
```

**Response:**
```json
{
    "status": "approved",
    "approval_id": "uuid-here"
}
```

#### Reject Action

```http
POST /api/approvals/{approval_id}/reject
Content-Type: application/json
X-User-Id: {user_id}

{
    "reason": "Optional rejection reason"
}
```

**Response:**
```json
{
    "status": "rejected",
    "approval_id": "uuid-here"
}
```

#### List Pending Approvals

```http
GET /api/approvals/pending?session_id={session_id}&agent_id={agent_id}
X-User-Id: {user_id}
```

**Response:**
```json
{
    "approvals": [
        {
            "approval_id": "uuid-1",
            "agent_id": "agent-123",
            "tool_name": "execute_sql_query",
            "status": "pending",
            "created_at": "2024-01-01T12:00:00Z",
            "expires_at": "2024-01-01T12:05:00Z"
        }
    ]
}
```

#### Notify Approval Request (Internal)

```http
POST /api/approvals/{approval_id}/notify
Content-Type: application/json

{
    "approval_id": "uuid-here",
    "agent_id": "agent-123",
    "user_id": "user-456",
    "session_id": "session-789",
    "tool_name": "execute_sql_query",
    "tool_arguments": {...},
    "timeout_seconds": 300,
    "metadata": {...}
}
```

**Note:** This endpoint is called internally by the agent factory service to notify the WebSocket service about approval requests.

---

## Usage Examples

### Example 1: Agent with SQL Query Approval

**Agent Configuration:**
```json
{
    "name": "Database Assistant",
    "enable_hil": true,
    "critical_tools": ["execute_sql_query"],
    "hil_timeout_seconds": 300
}
```

**User Flow:**
1. User: "Delete user with ID 123"
2. Agent attempts to call `execute_sql_query` with `DELETE` statement
3. Approval request appears in UI with SQL query details
4. User reviews and approves
5. Agent executes query and confirms deletion

### Example 2: Agent with Email Approval

**Agent Configuration:**
```json
{
    "name": "Email Assistant",
    "enable_hil": true,
    "critical_tools": ["send_email", "send_gmail_message"],
    "hil_timeout_seconds": 600
}
```

**User Flow:**
1. User: "Send email to john@example.com about the meeting"
2. Agent attempts to call `send_email`
3. Approval request shows recipient, subject, and body
4. User approves
5. Email is sent

### Example 3: Multiple Critical Tools

**Agent Configuration:**
```json
{
    "name": "Task Manager",
    "enable_hil": true,
    "critical_tools": [
        "create_task",
        "update_task",
        "delete_task",
        "execute_sql_query"
    ],
    "hil_timeout_seconds": 180
}
```

**Behavior:**
- All configured tools require approval
- Each tool call triggers separate approval request
- User can approve/reject each action independently

---

## Future Enhancements

### 1. React Flow Diagram Visualization

**Goal:** Visual representation of agent execution flow showing current node and HIL request state.

**Implementation:**
- Use React Flow library to render agent execution graph
- Highlight current execution node
- Show pending approval requests as special nodes
- Display tool call history and reasoning chain

**Example:**
```
[User Input] → [Agent Reasoning] → [Tool: execute_sql_query] ⏸️ [HIL Approval]
                                                              ↓
                                                      [User Decision]
                                                              ↓
                                              [Approved] → [Execute Tool] → [Response]
                                              [Rejected] → [Return Error] → [Response]
```

### 2. Approval History and Analytics

- Track approval/rejection rates per tool
- Analyze approval response times
- Generate reports on agent behavior
- Identify frequently rejected actions

### 3. Conditional Approvals

- Auto-approve based on rules (e.g., "approve if query only reads data")
- Context-aware approvals (e.g., "approve if user is admin")
- Batch approvals for multiple similar actions

### 4. Approval Delegation

- Allow users to delegate approval authority
- Set up approval workflows (e.g., require manager approval for certain actions)
- Escalation rules (auto-approve if no response after X minutes)

### 5. Enhanced Approval UI

- Show tool execution preview (what will happen)
- Display impact analysis (what will be affected)
- Provide rollback options for approved actions
- Show approval history for similar actions

### 6. Approval Templates

- Pre-configure approval workflows for common scenarios
- Quick-approve buttons for trusted actions
- Approval presets (e.g., "Always approve read-only queries")

---

## Troubleshooting

### Common Issues

#### 1. Approvals Not Appearing in UI

**Symptoms:** Tool calls are executed without approval requests appearing.

**Possible Causes:**
- HIL not enabled for the agent
- Tool not in `critical_tools` list
- WebSocket connection not established
- Session ID mismatch

**Solutions:**
1. Verify agent metadata contains `enable_hil: true`
2. Check that tool name matches exactly in `critical_tools`
3. Verify WebSocket connection status
4. Ensure `session_id` is correctly passed to agent execution

#### 2. Approval Timeout Issues

**Symptoms:** Approvals timeout even when user responds quickly.

**Possible Causes:**
- WebSocket message not received
- Approval status not updated in database
- Event not signaled to waiting tool wrapper

**Solutions:**
1. Check WebSocket message delivery logs
2. Verify database update succeeded
3. Check `hil_store.py` event signaling logic
4. Review timeout calculation (expires_at vs current time)

#### 3. Tool Execution After Rejection

**Symptoms:** Tool executes even after user rejects.

**Possible Causes:**
- Approval status check race condition
- Tool wrapper not properly checking status
- Status update not persisted

**Solutions:**
1. Verify approval status is checked before tool execution
2. Add logging to tool wrapper to trace approval flow
3. Check database for approval status after rejection

#### 4. Session ID Not Available

**Symptoms:** Approval requests show "default" session_id.

**Possible Causes:**
- Session ID not passed in agent execution context
- Context variable not set correctly
- Tool wrapper not retrieving session_id properly

**Solutions:**
1. Ensure `session_id` is passed in agent `ainvoke` call
2. Verify context variable is set before tool execution
3. Check tool wrapper session_id retrieval logic

### Debugging Tips

1. **Enable Logging:**
   ```python
   logger.setLevel(logging.DEBUG)
   ```

2. **Check Approval Records:**
   ```sql
   SELECT * FROM hil_approvals 
   WHERE session_id = 'your-session-id' 
   ORDER BY created_at DESC;
   ```

3. **Monitor WebSocket Messages:**
   - Check browser console for WebSocket messages
   - Verify `approval_request` messages are received
   - Check `approval_response` messages are sent

4. **Trace Tool Execution:**
   - Add breakpoints in tool wrapper
   - Log approval creation and status checks
   - Verify tool function is actually wrapped

---

## Conclusion

The Human-in-the-Loop (HIL) feature provides a robust mechanism for controlling agent actions through user approval. By leveraging WebSocket for real-time communication and a flexible configuration system, HIL enables fine-grained control over agent behavior while maintaining a seamless user experience.

For questions or issues, refer to the troubleshooting section or contact the development team.

---

**Last Updated:** 2024-01-01  
**Version:** 1.0.0  
**Maintainer:** Development Team

