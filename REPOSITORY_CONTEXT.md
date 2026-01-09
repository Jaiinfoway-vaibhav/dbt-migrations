# IntelliBooksStudio - Repository Context Document

**Generated:** January 9, 2026
**Purpose:** Comprehensive reference for understanding the repository structure, with focus on Human-in-the-Loop (HIL) dynamic agent creation and agent factory architecture.

---

## Table of Contents

1. [Repository Overview](#repository-overview)
2. [Architecture](#architecture)
3. [Human-in-the-Loop (HIL) System](#human-in-the-loop-hil-system)
4. [Dynamic Agent Creation](#dynamic-agent-creation)
5. [Agent Factory Architecture](#agent-factory-architecture)
6. [Key Technologies](#key-technologies)
7. [Service Ports & URLs](#service-ports--urls)
8. [Database Schema](#database-schema)
9. [Important Files Reference](#important-files-reference)
10. [Development Workflows](#development-workflows)

---

## Repository Overview

### Project Description
IntelliBooksStudio is an AI-powered knowledge management platform featuring:
- **RAG (Retrieval-Augmented Generation)** pipeline with multi-format document processing
- **20+ MCP (Model Context Protocol) integrations** (Gmail, Slack, GitHub, Notion, etc.)
- **Dynamic agent creation** with conversational workflow
- **Human-in-the-Loop (HIL)** approval system for critical operations
- **Knowledge graphs** with Neo4j for entity relationships
- **Real-time WebSocket** streaming for chat
- **Production-ready deployment** with Docker, PostgreSQL, Redis, RabbitMQ, Ray, Airflow

### Repository Structure

```
IntelliBooksStudio/
├── apps/
│   └── ui/                          # Next.js frontend application
│       ├── app/
│       │   ├── components/
│       │   │   └── studio/          # Agent studio UI components
│       │   │       ├── agent-creation/
│       │   │       │   └── ConversationalAgentCreation.tsx
│       │   │       ├── chat/
│       │   │       │   ├── MessageList.tsx
│       │   │       │   └── ApprovalRequestModal.tsx
│       │   │       ├── AgentListPanel.tsx
│       │   │       └── AgentStudioView.tsx
│       │   └── lib/
│       │       ├── api/             # API client functions
│       │       │   ├── agent_factory.ts
│       │       │   └── sessions.ts
│       │       └── hooks/           # React Query hooks
│       │           ├── use-agents.ts
│       │           └── use-studio-session.ts
│       └── __tests__/               # Jest tests
│
├── services/
│   ├── agent_factory/               # CORE: Dynamic agent creation service
│   │   └── src/
│   │       ├── factory.py           # DeepAgentFactory - creates agents
│   │       ├── dynamic_agent.py     # DynamicDeepAgent wrapper
│   │       ├── main.py              # FastAPI endpoints
│   │       ├── workflow.py          # AgentCreationWorkflow
│   │       ├── plan_generator.py    # AgentPlanGenerator
│   │       ├── hil_store.py         # HIL approval database operations
│   │       ├── hil_middleware.py    # HIL LangChain middleware
│   │       ├── hil_smart_approval.py # Smart auto-approval with LLM
│   │       ├── hil_custom_rules.py  # Rule-based approval logic
│   │       ├── hil_interrupt_handler.py
│   │       ├── hil_decision_handler.py
│   │       ├── tool_manager.py      # Tool discovery and management
│   │       ├── agent_matcher.py     # Find similar agents
│   │       ├── agent_reuse.py       # Agent reuse logic
│   │       ├── storage.py           # Database operations
│   │       ├── database.py          # Database utilities
│   │       └── models.py            # Pydantic models
│   │
│   ├── websocket/                   # Real-time WebSocket service
│   │   └── src/
│   │       ├── main.py              # WebSocket server
│   │       ├── connection_manager.py # WebSocket connection pool
│   │       └── handlers/
│   │           ├── chat_handler.py  # Chat message processing
│   │           ├── approval_handler.py # HIL approval handling
│   │           ├── smart_handler.py
│   │           └── research_handler.py
│   │
│   ├── agents/                      # Agent execution service
│   │   └── src/
│   │       ├── agents/
│   │       │   ├── chat_agent.py
│   │       │   ├── mcp_chat_agent.py
│   │       │   └── research_agent.py
│   │       ├── llm_factory.py       # LLM provider abstraction
│   │       ├── middleware.py        # Guardrails, compliance
│   │       └── memory.py            # Memory management
│   │
│   ├── rag/                         # RAG service (Python)
│   ├── mcp-gateway/                 # MCP server orchestration
│   ├── mcp-servers/                 # MCP server implementations
│   │   └── src/
│   │       ├── gmail_server.py
│   │       ├── github_server.py
│   │       ├── slack_server.py
│   │       └── database_server.py
│   │
│   ├── daily-briefing/              # Intelligence & insights
│   ├── context-aggregator/          # Multi-source context building
│   └── intelligence-engine/         # AI-powered analysis
│
├── packages/
│   ├── shared/                      # Shared Python utilities
│   └── ab-testing/                  # A/B testing utilities
│
├── infrastructure/
│   ├── docker/                      # Docker Compose configs
│   │   └── init-scripts/            # Database initialization
│   │       ├── 05_hil_approvals_schema.sql
│   │       └── 06_claims_schema.sql
│   └── airflow/                     # Airflow DAGs
│
├── docs/
│   ├── HIL_TECHNICAL_DOCUMENTATION.md  # Comprehensive HIL docs
│   └── docusaurus/
│       └── docs/
│           └── architecture/
│               ├── agent-creation.md
│               └── production-architecture.md
│
├── .cursorignore                    # Files to exclude from Claude Code
├── .env.example                     # Environment variables template
├── package.json                     # Root package.json with scripts
└── README.md                        # Quick start guide
```

---

## Architecture

### High-Level System Architecture

```mermaid
graph TB
    UI[Next.js UI :3000] --> WS[WebSocket Service :8004]
    UI --> AF[Agent Factory :8007]
    UI --> RAG[RAG Service :8002]

    WS --> AF
    WS --> AG[Agents Service :8001]
    WS --> Redis[Redis :6379]

    AF --> PG[(PostgreSQL :5432)]
    AF --> MCP[MCP Gateway :8005]
    AF --> AG

    MCP --> MCP1[Gmail MCP]
    MCP --> MCP2[GitHub MCP]
    MCP --> MCP3[Slack MCP]
    MCP --> MCP4[Database MCP]

    RAG --> ChromaDB[ChromaDB :8000]
    RAG --> PG

    AG --> Neo4j[Neo4j :7474/7687]

    style AF fill:#f9a825,stroke:#f57c00,stroke-width:3px
    style WS fill:#42a5f5,stroke:#1976d2,stroke-width:3px
    style MCP fill:#66bb6a,stroke:#388e3c,stroke-width:2px
```

### Service Communication Flow

1. **User Interaction** → Next.js UI (Port 3000)
2. **Agent Creation** → Agent Factory API (Port 8007)
3. **Chat/Execution** → WebSocket Service (Port 8004)
4. **Tool Calls** → MCP Gateway (Port 8005) → Specific MCP Servers
5. **Knowledge Search** → RAG Service (Port 8002) → ChromaDB/PostgreSQL
6. **State Management** → Redis (Port 6379)
7. **Data Persistence** → PostgreSQL (Port 5432)

---

## Human-in-the-Loop (HIL) System

### Overview

The HIL system provides **runtime approval gates** for critical agent operations. When an agent attempts to execute a "critical tool" (e.g., database writes, email sending, file deletion), the execution pauses and requests user approval before proceeding.

### Key Features

1. **Real-time approval requests** via WebSocket (no polling)
2. **Configurable critical tools** per agent
3. **Smart auto-approval** using LLM analysis
4. **Custom rule-based approval** logic
5. **Timeout handling** (default: 5 minutes)
6. **Inline UI** components in chat
7. **Session isolation** for approval requests
8. **Audit trail** in database

### Architecture Flow

```mermaid
sequenceDiagram
    participant User
    participant UI
    participant WS as WebSocket
    participant AF as Agent Factory
    participant Agent
    participant HILStore
    participant DB

    User->>UI: Sends message
    UI->>WS: WebSocket message
    WS->>AF: Load agent config
    AF->>Agent: Execute with HIL
    Agent->>Agent: Calls critical tool
    Agent->>HILStore: Create approval request
    HILStore->>DB: Store approval
    Agent->>WS: Send approval_request
    WS->>UI: Display approval UI
    User->>UI: Approve/Reject
    UI->>WS: Send approval_response
    WS->>HILStore: Update approval
    HILStore->>Agent: Signal approval
    Agent->>Agent: Execute tool (if approved)
    Agent->>WS: Return response
    WS->>UI: Display result
```

### Components

#### 1. HIL Store (`services/agent_factory/src/hil_store.py`)

**Purpose:** Database operations and event management for approvals

**Key Functions:**
- `create_approval()` - Create approval request in database
- `get_approval()` - Retrieve approval by ID
- `update_approval()` - Update approval status (approved/rejected/timeout)
- `wait_for_approval()` - Wait for user decision using asyncio.Event (WebSocket-based)
- `cleanup_expired_approvals()` - Mark expired approvals as timeout

**Event Management:**
```python
# Module-level event store for WebSocket-based waiting
_approval_events: Dict[str, asyncio.Event] = {}
_approval_status_cache: Dict[str, str] = {}

# When approval decision received via WebSocket:
def set_approval_status(approval_id: str, status: str):
    _approval_status_cache[approval_id] = status
    if approval_id in _approval_events:
        _approval_events[approval_id].set()  # Wake up waiting tool wrapper
```

#### 2. HIL Middleware (`services/agent_factory/src/hil_middleware.py`)

**Purpose:** Integrate with LangChain's native HumanInTheLoopMiddleware

**Implementation:**
```python
def create_hil_middleware(
    hil_config: Dict[str, Any],
    critical_tools: List[str],
    llm_model: Optional[Any] = None,
) -> Optional[Any]:
    """
    Create HIL middleware using LangChain's HumanInTheLoopMiddleware.

    Builds interrupt_on mapping: {"tool_name": True} for critical tools.
    Decision handler evaluates rules at runtime to auto-approve or escalate.
    """
    if not hil_config.get("enable_hil", False):
        return None

    interrupt_on = {tool_name: True for tool_name in critical_tools}
    middleware = HumanInTheLoopMiddleware(interrupt_on=interrupt_on)
    return middleware
```

#### 3. Smart Auto-Approval (`services/agent_factory/src/hil_smart_approval.py`)

**Purpose:** Use LLM to analyze tool calls and determine if approval is needed

**Flow:**
1. Tool call intercepted by HIL middleware
2. LLM analyzes: risk level, impact, safety, user intent
3. Returns decision: `should_approve` (bool), `confidence` (0-1), `reason`
4. If confidence > threshold (default: 0.8), auto-approve
5. Otherwise, escalate to human

**Example Analysis Prompt:**
```
You are an AI safety analyzer. Determine if this tool call requires human approval:

Tool Call:
- Tool: execute_sql_query
- Arguments: {"query": "SELECT * FROM users WHERE id = 123"}

Analyze:
1. Risk Level: LOW, MEDIUM, or HIGH
2. Impact: What would happen if this executes?
3. Safety: Is this routine and safe?
4. Recommendation: Auto-approve or human review?

Consider:
- Read-only operations (SELECT) are generally safe
- Data modifications (INSERT/UPDATE/DELETE) need scrutiny
- External actions (emails, API calls) should be reviewed
```

#### 4. Custom Rule-Based Approval (`services/agent_factory/src/hil_custom_rules.py`)

**Purpose:** Deterministic rule-based approval logic

**Example Rules:**
- Auto-approve SELECT queries
- Auto-approve if amount < $300
- Auto-approve read-only operations
- Require approval for DELETE operations
- Require approval for external communications

**Rule Configuration:**
```python
# In agent metadata:
{
  "hil_custom_rules": [
    {
      "tool_name": "process_claim",
      "conditions": [
        {"field": "claim_amount", "operator": "less_than", "value": 300}
      ],
      "action": "auto_approve"
    }
  ]
}
```

#### 5. Frontend Components

**ApprovalRequestModal.tsx** (`apps/ui/app/components/studio/chat/ApprovalRequestModal.tsx`)
- Displays tool name, arguments, countdown timer
- Approve/Reject buttons
- Optional reason input

**MessageList.tsx** - Renders approval requests inline in chat

**WebSocketContext.tsx** - Handles `approval_request` and `approval_response` messages

### Configuration

**Agent Creation with HIL:**
```typescript
{
  "enable_hil": true,
  "critical_tools": ["execute_sql_query", "send_email", "delete_file"],
  "hil_timeout_seconds": 300,
  "hil_approval_mode": "smart",  // "smart" | "always" | "rules"
  "hil_smart_approval_enabled": true,
  "hil_smart_approval_confidence_threshold": 0.8,
  "hil_custom_rules": [...]
}
```

### Database Schema

**Table: `hil_approvals`**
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

-- Indexes for performance
CREATE INDEX idx_hil_approvals_agent_id ON hil_approvals(agent_id);
CREATE INDEX idx_hil_approvals_session_id ON hil_approvals(session_id);
CREATE INDEX idx_hil_approvals_status ON hil_approvals(status);
CREATE INDEX idx_hil_approvals_expires_at ON hil_approvals(expires_at);
```

### WebSocket Protocol

**Approval Request Message (Backend → Frontend):**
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
  }
}
```

**Approval Response Message (Frontend → Backend):**
```json
{
  "type": "approval_response",
  "approval_id": "uuid-here",
  "decision": "approved",  // or "rejected"
  "reason": "Optional reason text",
  "session_id": "session-789"
}
```

### API Endpoints

**POST** `/api/approvals/{approval_id}/approve`
- Approve an action
- Body: `{"reason": "Optional approval reason"}`
- Header: `X-User-Id: {user_id}`

**POST** `/api/approvals/{approval_id}/reject`
- Reject an action
- Body: `{"reason": "Optional rejection reason"}`
- Header: `X-User-Id: {user_id}`

**GET** `/api/approvals/pending?session_id={session_id}`
- List pending approvals
- Header: `X-User-Id: {user_id}`

---

## Dynamic Agent Creation

### Overview

The dynamic agent creation system allows users to create specialized AI agents through natural language prompts or structured configurations. The system uses a **conversational workflow** with approval gates.

### User Flow

```mermaid
flowchart TB
    A[User Request] --> B[Analysis & Planning]
    B --> C[Propose Plan to User]
    C --> D[User Review & Modification]
    D --> E{User Approves?}
    E -->|No| D
    E -->|Yes| F[Credential Collection]
    F --> G[Agent Creation]
    G --> H[Persistence & Registration]
    H --> I[Agent Available]
```

### Workflow States

| State | Description |
|-------|-------------|
| `initial_request` | User just made the request |
| `plan_generated` | Plan created, waiting for review |
| `plan_modification` | User requested changes |
| `plan_approved` | User approved, waiting for credentials |
| `credentials_collected` | Credentials provided |
| `creation_in_progress` | Creating agent |
| `active` | Agent created and ready |
| `failed` | Creation failed |

### Components

#### 1. ConversationalAgentCreation UI Component

**Location:** `apps/ui/app/components/studio/agent-creation/ConversationalAgentCreation.tsx`

**Features:**
- Natural language prompt input
- Clarification question handling
- Commentable plan sections (tools, subagents, capabilities)
- Diff view for plan modifications
- Credential collection UI
- Success/error states

**Key Hooks:**
- `useCreateWorkflow()` - Start agent creation workflow
- `useWorkflowPlan()` - Fetch current plan
- `useProcessComments()` - Submit user comments for plan modification
- `useApprovePlan()` - Approve the plan
- `useProvideCredentials()` - Submit credentials
- `useCreateAgent()` - Finalize agent creation

#### 2. AgentCreationWorkflow

**Location:** `services/agent_factory/src/workflow.py`

**Responsibilities:**
- Parse user prompts
- Generate agent plans using LLM
- Handle clarification questions
- Process user comments/modifications
- Track workflow state

#### 3. AgentPlanGenerator

**Location:** `services/agent_factory/src/plan_generator.py`

**Responsibilities:**
- Analyze user requirements
- Select appropriate tools (MCP + custom)
- Design sub-agents if needed
- Estimate credential requirements
- Generate system prompts

### Agent Plan Structure

```json
{
  "name": "RFP Drafting Agent",
  "description": "Agent that helps draft Request for Proposals",
  "system_prompt": "You are an expert RFP writer...",
  "tools": [
    {
      "name": "search_documents",
      "type": "custom",
      "description": "Searches through existing RFP templates",
      "justification": "Needed to find similar RFPs for reference"
    },
    {
      "name": "gmail_send",
      "type": "mcp",
      "server": "gmail-mcp",
      "description": "Send email via Gmail",
      "justification": "Send drafted RFP to stakeholders"
    }
  ],
  "sub_agents": [
    {
      "name": "research-assistant",
      "description": "Researches RFP requirements",
      "system_prompt": "You are a research specialist...",
      "tools": ["search_documents", "query_knowledge_base"]
    }
  ],
  "capabilities": ["read", "write", "analyze"],
  "trust_level": "verified",
  "estimated_credentials": [
    {
      "name": "gmail_oauth",
      "type": "oauth",
      "provider": "google",
      "scopes": ["gmail.send"]
    }
  ],
  "enable_hil": true,
  "critical_tools": ["gmail_send"],
  "hil_timeout_seconds": 300
}
```

### Agent Reuse

The system detects similar existing agents to avoid duplicates:

**Matching Criteria:**
- Tools overlap
- Sub-agents similarity
- Capabilities match
- Trust level match

**Match Score:** If similarity > 90%, suggest reusing existing agent

**Benefits:**
- Storage efficiency
- Faster setup
- Credential isolation maintained

---

## Agent Factory Architecture

### DeepAgentFactory Class

**Location:** `services/agent_factory/src/factory.py`

**Purpose:** Factory for creating fully functional Deep Agent instances

### Agent Creation Process

```python
async def create_agent(
    agent_config: Dict[str, Any],
    user_id: str,
) -> Dict[str, Any]:
    """
    Steps:
    1. Build system prompt from config
    2. Get available tools (MCP + custom)
    3. Setup middleware (guardrails, compliance, HIL)
    4. Configure memory backend (optional)
    5. Build sub-agents (optional)
    6. Create checkpointer for HIL (MemorySaver or Redis)
    7. Create Deep Agent via create_deep_agent()
    8. Cache agent instance for reuse
    9. Return agent info with checkpointer
    """
```

**Key Features:**

1. **Tool Building** (`_build_tools_list`)
   - MCP tools via gateway
   - Custom tools (knowledge_search, read_uploaded_file, etc.)
   - Agent-specific connection mapping
   - HIL wrapper for critical tools

2. **Middleware Setup**
   - GuardrailsMiddleware (PII detection, prompt injection, toxic content)
   - ComplianceMiddleware (policy enforcement)
   - HILMiddleware (tool interruption)

3. **Sub-Agent Building** (`_build_subagents`)
   - Recursive tool building for each sub-agent
   - HIL interrupt_on configuration propagation
   - Agent-specific isolation

4. **Checkpointer Setup** (Critical for HIL)
   - MemorySaver for in-memory state
   - RedisCheckpointSaver for persistent state
   - **Shared checkpointer cache** per agent_id (preserves state across recreations)

### Tool Management

#### Tool Types

1. **MCP Tools** - Accessed via MCP Gateway
   - Gmail, GitHub, Slack, Notion, ClickUp, etc.
   - Connection mapping for agent-specific credentials
   - Server name routing

2. **Custom Tools** - Built-in functionality
   - `knowledge_search` - RAG search with agent isolation
   - `read_uploaded_file` - Read agent-specific uploaded files
   - `search_snowflake_policy` - Mock policy database
   - `process_claim` - Insurance claim processing
   - `query_pending_claims` - Analytics queries

3. **Generated Tools** - User-created via tool generator
   - Code generation from descriptions
   - Stored in tool registry
   - Execution via tool executor

#### Tool Wrapper for HIL

```python
def _wrap_tool_with_hil(
    tool_func: Any,
    tool_name: str,
    agent_id: Optional[str],
    user_id: str,
    hil_config: Optional[Dict[str, Any]],
) -> Any:
    """
    Return tool as-is. HIL is handled by LangChain middleware.

    The middleware interrupts tools in critical_tools list, and the
    decision handler evaluates rules at runtime to auto-approve or
    escalate to human.
    """
    return tool_func
```

### Agent Instance Caching

**Location:** `services/websocket/src/handlers/chat_handler.py`

**Purpose:** Cache agent instances to preserve state across HIL interrupt/resume cycles

```python
# Agent cache: {(agent_id, user_id): {"deep_agent": ..., "checkpointer": ..., "created_at": ...}}
_agent_cache: dict = {}

async def _get_or_create_agent(agent_id: str, user_id: str, agent_config: dict = None):
    """
    Get agent from cache or create new one.
    CRITICAL: Same agent instance must handle: invoke → interrupt → approval → resume
    """
    cache_key = (agent_id, user_id)
    if cache_key in _agent_cache:
        return _agent_cache[cache_key]

    # Create new agent and cache
    factory = DeepAgentFactory()
    result = await factory.create_agent(agent_config, user_id)
    _agent_cache[cache_key] = {
        "deep_agent": result["deep_agent"],
        "checkpointer": result.get("checkpointer"),
        "created_at": time.time(),
    }
    return _agent_cache[cache_key]
```

### Agent Resume After HIL Approval

```python
async def _resume_agent_execution(
    session_id: str,
    agent_id: str,
    decisions: list,
    thread_id: str,
    user_id: str,
):
    """
    Resume agent execution after HIL approval using LangGraph Command.

    Steps:
    1. Get cached agent instance (MUST be same instance that was interrupted)
    2. Verify checkpointer exists
    3. Build Command(resume={"decisions": formatted_decisions})
    4. Invoke agent with same thread_id config
    5. LangGraph loads state from checkpointer and resumes
    """
    from langgraph.types import Command

    # Get cached agent
    agent_data = await _get_or_create_agent(agent_id, user_id)
    deep_agent = agent_data["deep_agent"]
    checkpointer = agent_data.get("checkpointer")

    # Resume with Command
    config = {"configurable": {"thread_id": thread_id}}
    resume_command = Command(resume={"decisions": decisions})
    result = await deep_agent.ainvoke(resume_command, config=config)
    return result
```

---

## Key Technologies

### Backend
- **Python 3.10+** - Core backend language
- **FastAPI** - Agent Factory, RAG, MCP Gateway APIs
- **LangChain / LangGraph** - Agent framework with HIL middleware
- **Deep Agents** - Agent orchestration framework
- **asyncpg** - Async PostgreSQL driver
- **httpx** - Async HTTP client
- **Redis** - Caching and session management
- **asyncio** - Event-driven HIL approval waiting

### Frontend
- **Next.js 14+** - React framework with App Router
- **TypeScript** - Type-safe frontend code
- **React Query (TanStack Query)** - Data fetching and caching
- **WebSocket API** - Real-time communication
- **Tailwind CSS** - Styling

### Databases
- **PostgreSQL** - Primary relational database
- **Redis** - Cache and session store
- **ChromaDB** - Vector embeddings for RAG
- **Neo4j** - Knowledge graph storage

### Infrastructure
- **Docker & Docker Compose** - Containerization
- **Airflow** - Workflow orchestration
- **RabbitMQ** - Message queue
- **Ray** - Distributed computing

---

## Service Ports & URLs

| Service | Port | URL | Description |
|---------|------|-----|-------------|
| UI (Next.js) | 3000 | http://localhost:3000 | Main frontend |
| Documentation | 3030 | http://localhost:3030 | Docusaurus docs |
| Agents | 8001 | http://localhost:8001 | Agent execution |
| RAG Service | 8002 | http://localhost:8002 | Document processing |
| WebSocket | 8004 | ws://localhost:8004 | Real-time chat |
| MCP Gateway | 8005 | http://localhost:8005 | MCP orchestration |
| Context Aggregator | 8006 | http://localhost:8006 | Multi-source context |
| **Agent Factory** | **8007** | http://localhost:8007 | **Dynamic agent creation** |
| Daily Briefing | 8008 | http://localhost:8008 | Intelligence insights |
| PostgreSQL | 5432 | postgresql://localhost:5432 | Primary database |
| Redis | 6379 | redis://localhost:6379 | Cache |
| ChromaDB | 8000 | http://localhost:8000 | Vector DB |
| Neo4j Browser | 7474 | http://localhost:7474 | Graph DB UI |
| Neo4j Bolt | 7687 | bolt://localhost:7687 | Graph DB protocol |
| RabbitMQ | 5672 | amqp://localhost:5672 | Message queue |
| RabbitMQ UI | 15672 | http://localhost:15672 | Management UI |
| Ray Dashboard | 8265 | http://localhost:8265 | Distributed computing |

---

## Database Schema

### Key Tables

#### 1. dynamic_agents
```sql
CREATE TABLE dynamic_agents (
    agent_id VARCHAR(255) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    system_prompt TEXT,
    llm_config JSONB DEFAULT '{}',
    tools JSONB DEFAULT '[]',
    sub_agents JSONB DEFAULT '[]',
    memory JSONB DEFAULT '{}',
    metadata JSONB DEFAULT '{}',  -- HIL config stored here
    status VARCHAR(50) DEFAULT 'active',
    created_by VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

#### 2. hil_approvals
*(See HIL System section above for full schema)*

#### 3. agent_files
```sql
CREATE TABLE agent_files (
    file_id VARCHAR(255) PRIMARY KEY,
    agent_id VARCHAR(255) REFERENCES dynamic_agents(agent_id) ON DELETE CASCADE,
    user_id VARCHAR(255) NOT NULL,
    session_id VARCHAR(255),
    filename VARCHAR(255) NOT NULL,
    file_type VARCHAR(100),
    file_path TEXT,
    file_size_bytes INTEGER,
    extracted_text TEXT,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

#### 4. agent_connections
```sql
CREATE TABLE agent_connections (
    mapping_id VARCHAR(255) PRIMARY KEY,
    agent_id VARCHAR(255) REFERENCES dynamic_agents(agent_id) ON DELETE CASCADE,
    user_id VARCHAR(255) NOT NULL,
    mcp_server_name VARCHAR(255) NOT NULL,
    connection_id VARCHAR(255) NOT NULL,  -- Nango connection ID
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(agent_id, user_id, mcp_server_name)
);
```

#### 5. agent_workflows
```sql
CREATE TABLE agent_workflows (
    workflow_id VARCHAR(255) PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    session_id VARCHAR(255),
    prompt TEXT NOT NULL,
    state VARCHAR(50) NOT NULL,  -- initial_request, plan_generated, etc.
    plan JSONB,
    credentials JSONB DEFAULT '{}',
    agent_id VARCHAR(255) REFERENCES dynamic_agents(agent_id),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

---

## Important Files Reference

### Core HIL Implementation
| File | Purpose |
|------|---------|
| `services/agent_factory/src/hil_store.py` | Database operations, event management |
| `services/agent_factory/src/hil_middleware.py` | LangChain middleware integration |
| `services/agent_factory/src/hil_smart_approval.py` | LLM-based auto-approval |
| `services/agent_factory/src/hil_custom_rules.py` | Rule-based approval logic |
| `services/agent_factory/src/hil_interrupt_handler.py` | Interrupt handling |
| `services/agent_factory/src/hil_decision_handler.py` | Decision routing |
| `services/websocket/src/handlers/approval_handler.py` | WebSocket approval handling |
| `infrastructure/docker/init-scripts/05_hil_approvals_schema.sql` | Database schema |

### Agent Factory Core
| File | Purpose |
|------|---------|
| `services/agent_factory/src/factory.py` | DeepAgentFactory class (1499 lines) |
| `services/agent_factory/src/main.py` | FastAPI endpoints |
| `services/agent_factory/src/workflow.py` | AgentCreationWorkflow |
| `services/agent_factory/src/plan_generator.py` | AgentPlanGenerator |
| `services/agent_factory/src/dynamic_agent.py` | DynamicDeepAgent wrapper |
| `services/agent_factory/src/tool_manager.py` | Tool discovery |
| `services/agent_factory/src/storage.py` | Database operations |

### Frontend Components
| File | Purpose |
|------|---------|
| `apps/ui/app/components/studio/agent-creation/ConversationalAgentCreation.tsx` | Main creation UI |
| `apps/ui/app/components/studio/chat/ApprovalRequestModal.tsx` | HIL approval UI |
| `apps/ui/app/components/studio/chat/MessageList.tsx` | Chat message rendering |
| `apps/ui/app/components/studio/AgentStudioView.tsx` | Studio container |
| `apps/ui/app/lib/api/agent_factory.ts` | API client |
| `apps/ui/app/lib/hooks/use-agents.ts` | React Query hooks |

### Documentation
| File | Purpose |
|------|---------|
| `docs/HIL_TECHNICAL_DOCUMENTATION.md` | Comprehensive HIL docs (773 lines) |
| `docs/docusaurus/docs/architecture/agent-creation.md` | Agent creation flow |
| `README.md` | Quick start guide |

---

## Development Workflows

### Starting the Development Environment

```bash
# 1. Install dependencies
pnpm install

# 2. Start infrastructure (databases only)
cd infrastructure/docker
docker-compose up -d
cd ../..

# 3. Run all services with hot reload
pnpm dev:all
```

### Individual Services

```bash
pnpm dev:ui           # Frontend (port 3000)
pnpm dev:ws           # WebSocket (port 8004)
pnpm dev:agent_factory # Agent Factory (port 8007)
pnpm dev:rag          # RAG service (port 8002)
pnpm dev:agents       # Agents service (port 8001)
```

### Testing HIL System

1. Create an agent with HIL enabled:
   ```bash
   POST http://localhost:8007/api/agents
   {
     "name": "Test Agent",
     "enable_hil": true,
     "critical_tools": ["execute_sql_query", "send_email"],
     "hil_timeout_seconds": 300
   }
   ```

2. Start a chat session with the agent
3. Trigger a critical tool call (e.g., "Delete user 123")
4. Approval request appears in UI
5. Approve/reject and observe execution

### Debugging HIL Issues

**Check approval records:**
```sql
SELECT * FROM hil_approvals
WHERE session_id = 'your-session-id'
ORDER BY created_at DESC;
```

**Monitor WebSocket messages:**
- Browser console: Check for `approval_request` and `approval_response` messages
- Backend logs: `docker-compose logs -f websocket`

**Verify checkpointer state:**
- Check logs for "Found X checkpoint(s) for thread_id=..."
- Verify agent cache: Logs show "♻️ Reusing cached agent instance"

---

## Best Practices

### HIL Configuration

1. **Be selective with critical_tools** - Only mark truly critical operations
2. **Set reasonable timeouts** - Default 5 minutes, adjust based on UX
3. **Use smart approval for routine operations** - Reduce user fatigue
4. **Implement custom rules for domain logic** - E.g., auto-approve small transactions
5. **Test approval flow end-to-end** - Ensure state preservation across resume

### Agent Creation

1. **Reuse existing agents when possible** - Check similarity before creating
2. **Use agent-specific connections** - Isolate credentials per agent
3. **Enable HIL for destructive operations** - Databases, emails, external APIs
4. **Configure appropriate trust levels** - Match tool permissions to trust level
5. **Test with minimal tools first** - Add complexity incrementally

### Performance Considerations

1. **Cache agent instances** - Reuse across requests (especially for HIL resume)
2. **Use connection pooling** - For database and HTTP clients
3. **Implement cleanup jobs** - Remove expired approvals periodically
4. **Monitor WebSocket connections** - Limit concurrent connections per user
5. **Use Redis for distributed state** - For multi-instance deployments

---

## Environment Variables

### Required
```env
# Clerk Authentication
CLERK_SECRET_KEY=sk_test_your-clerk-secret
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=pk_test_your-clerk-key

# LLM Providers
OPENROUTER_API_KEY=your-openrouter-key
OPENAI_API_KEY=your-openai-key (optional)
ANTHROPIC_API_KEY=your-anthropic-key (optional)

# Database
POSTGRES_URL=postgresql://user:pass@localhost:5432/intellibooks
DATABASE_URL=postgresql://user:pass@localhost:5432/intellibooks

# Redis
REDIS_URL=redis://localhost:6379
```

### Optional
```env
# OAuth Integrations (Nango)
NANGO_SECRET_KEY=your-nango-secret-key

# Observability (Sentry)
NEXT_PUBLIC_SENTRY_DSN=your-sentry-dsn
NEXT_PUBLIC_SENTRY_ENABLED=true

# Service URLs (defaults shown)
MCP_GATEWAY_URL=http://localhost:8005
AGENT_SERVICE_URL=http://localhost:8001
AGENT_FACTORY_URL=http://localhost:8007
WEBSOCKET_URL=ws://localhost:8004
```

---

## Troubleshooting

### Common Issues

**1. HIL approvals not appearing in UI**
- Check agent metadata: `enable_hil: true`
- Verify tool is in `critical_tools` list
- Confirm WebSocket connection established
- Check session_id matches between components

**2. Agent resume fails after approval**
- Verify checkpointer exists: Check logs for "Checkpointer type: ..."
- Confirm agent instance cached: Look for "♻️ Reusing cached agent"
- Check thread_id consistency: Must match original execution
- Verify checkpoint state saved: "Found X checkpoint(s)"

**3. MCP tools not working**
- Ensure MCP Gateway running: `curl http://localhost:8005/health`
- Check MCP server status: Logs in `mcp-gateway`
- Verify connection mapping: Check `agent_connections` table
- Test tool directly via gateway: `/api/mcp/call`

**4. Agent creation fails**
- Check logs in Agent Factory: `docker-compose logs -f agent-factory`
- Verify database schema: Run init scripts
- Check tool availability: `/api/tools/available`
- Validate agent config: Missing required fields

---

## Future Enhancements

### Planned Features

1. **React Flow Diagram Visualization** - Visual agent execution graph with HIL states
2. **Approval History & Analytics** - Track approval rates, response times
3. **Conditional Approvals** - Auto-approve based on context (user role, time, etc.)
4. **Approval Delegation** - Delegate approval authority to other users
5. **Enhanced Approval UI** - Show impact analysis, rollback options
6. **Approval Templates** - Pre-configure workflows for common scenarios

### Architecture Improvements

1. **Multi-instance Agent Factory** - Horizontal scaling with Redis state
2. **Agent versioning** - Track agent config changes over time
3. **Tool marketplace** - Share and discover community tools
4. **Agent templates** - Pre-built agents for common use cases
5. **Advanced analytics** - Agent performance metrics, cost tracking

---

## Contact & Support

For questions or issues:
- Check documentation: http://localhost:3030
- Review troubleshooting section above
- Check GitHub issues (if applicable)
- Review logs: `docker-compose logs -f [service-name]`

---

**Document Version:** 1.0.0
**Last Updated:** January 9, 2026
**Repository:** IntelliBooksStudio
**Branch:** feature/agent-creation
