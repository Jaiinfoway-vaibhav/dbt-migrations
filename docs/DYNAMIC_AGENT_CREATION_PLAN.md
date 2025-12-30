# Dynamic Agent Creation Workflow - Implementation Plan

## Executive Summary

This plan outlines the implementation of a **workflow system that dynamically creates new agents** using Deep Agents framework. The system will allow users to create specialized agents on-demand through natural language prompts or structured configurations.

---

## 1. Current State Analysis

### Existing Infrastructure

✅ **What We Have:**
- **Agent Factory Service** (`services/agent-factory/`) - Basic agent config storage (in-memory)
- **Deep Agents Integration** - Used in ResearchAgent, AnalyticsAgent, ComplianceAgent
- **BaseAgent Framework** - Standardized agent interface with Identity Cards and DNA Blueprints
- **Agent Registry** - For discovering and managing agents
- **MCP Gateway** - For tool integration (Gmail, GitHub, Zoho, etc.)
- **Middleware Stack** - GuardrailsMiddleware, ComplianceMiddleware
- **Memory Backends** - FilesystemBackend, StateBackend for long-term memory

### Current Limitations

❌ **What's Missing:**
1. Agent Factory only stores configs, doesn't create executable Deep Agent instances
2. No workflow to generate agent configs from user prompts intelligently
3. Created agents aren't integrated with BaseAgent framework
4. No persistence layer (agents lost on restart)
5. No agent lifecycle management (start, stop, update, delete)
6. No integration with agent registry for discovery

---

## 2. Architecture Overview

### High-Level User Flow (Interactive Workflow)

```
Step 1: User Request
    │
    "Create an agent for RFP drafting"
    │
    ▼
┌─────────────────────────────────────┐
│  Step 2: Analysis & Planning        │
│  - LLM analyzes request             │
│  - Identifies required capabilities │
│  - Determines needed tools          │
│  - Designs sub-agents structure     │
│  - Generates comprehensive plan      │
└─────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────┐
│  Step 3: Propose Plan to User       │
│  - Agent description                │
│  - List of tools                    │
│  - Sub-agents configuration         │
│  - Capabilities breakdown           │
│  - Returns: Plan Proposal (draft)   │
└─────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────┐
│  Step 4: User Review & Modification │
│  - User reviews plan                │
│  - User requests changes            │
│  - System modifies plan             │
│  - Iterate until approved           │
└─────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────┐
│  Step 5: User Approval              │
│  - User approves final plan         │
│  - System identifies credentials   │
│  - Returns: Credential requirements │
└─────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────┐
│  Step 6: Credential Collection      │
│  - System requests credentials      │
│  - User provides API keys/creds     │
│  - Credentials encrypted & stored   │
└─────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────┐
│  Step 7: Agent Creation             │
│  - Create tools with credentials    │
│  - Create sub-agents                │
│  - Create main Deep Agent           │
│  - Wrap in BaseAgent                │
└─────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────┐
│  Step 8: Persistence & Registration │
│  - Store in database                │
│  - Register in Agent Registry      │
│  - Make available in UI             │
└─────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────┐
│  Step 9: Agent Available            │
│  - User sees agent in UI            │
│  - User can select and use agent    │
│  - Agent executes tasks             │
└─────────────────────────────────────┘
```

---

## 3. Implementation Plan

### Phase 1: Enhanced Agent Factory Service

#### 3.1 Core Components

**A. Dynamic Agent Wrapper Class**
```python
# services/agent-factory/src/dynamic_agent.py

class DynamicDeepAgent(BaseAgent):
    """
    Wrapper that combines Deep Agents with BaseAgent framework.
    Provides unified interface for dynamically created agents.
    """
    
    def __init__(
        self,
        agent_config: AgentIdentity,
        deep_agent_instance: Any,  # The actual Deep Agent
        llm_config: AgentConfig,
    ):
        # Initialize BaseAgent with config
        # Store deep_agent_instance
        # Set up middleware, tools, etc.
    
    async def execute(self, input_data, context):
        # Delegate to deep_agent.ainvoke()
        # Format response as AgentResult
        # Apply guardrails
```

**B. Agent Factory Core**
```python
# services/agent-factory/src/factory.py

class DeepAgentFactory:
    """
    Factory for creating Deep Agent instances dynamically.
    """
    
    async def create_agent(
        self,
        config: AgentIdentity,
        llm_config: AgentConfig,
    ) -> DynamicDeepAgent:
        """
        Creates a fully functional Deep Agent wrapped in BaseAgent.
        
        Steps:
        1. Build system prompt from config
        2. Get available tools (MCP + custom)
        3. Setup middleware (guardrails, compliance)
        4. Configure memory backend (optional)
        5. Create Deep Agent via create_deep_agent()
        6. Wrap in DynamicDeepAgent
        7. Register in agent registry
        8. Persist to database
        """
```

**C. Agent Plan Generator**
```python
# services/agent-factory/src/plan_generator.py

class AgentPlanGenerator:
    """
    Uses LLM to generate comprehensive agent plans from natural language.
    """
    
    async def generate_plan_from_prompt(
        self,
        user_prompt: str,
        available_tools: List[Dict],
    ) -> Dict[str, Any]:
        """
        Analyzes user prompt and generates comprehensive agent plan.
        
        Uses LLM to determine:
        - Agent name and detailed description
        - Required skills with descriptions
        - Tool selection with justifications
        - Sub-agents structure (if needed)
        - Capabilities needed
        - Trust level
        - System prompt outline
        
        Returns:
        {
            "name": "RFP Drafting Agent",
            "description": "Comprehensive agent for drafting Request for Proposals...",
            "tools": [
                {
                    "name": "search_documents",
                    "description": "Searches through existing RFP templates and documents",
                    "type": "custom",
                    "justification": "Needed to find similar RFPs for reference"
                },
                {
                    "name": "get_gmail_messages",
                    "description": "Accesses email to find RFP requirements",
                    "type": "mcp",
                    "server": "gmail",
                    "justification": "User may receive RFP requirements via email"
                }
            ],
            "sub_agents": [
                {
                    "name": "research-assistant",
                    "description": "Researches RFP requirements and gathers information",
                    "system_prompt": "You are a research specialist...",
                    "tools": ["search_documents", "query_knowledge_base", "get_gmail_messages"],
                    "justification": "Specialized agent for information gathering"
                },
                {
                    "name": "draft-writer",
                    "description": "Writes and structures RFP drafts",
                    "system_prompt": "You are a technical writer...",
                    "tools": ["write_file", "edit_file", "read_file"],
                    "justification": "Specialized agent for document creation"
                }
            ],
            "capabilities": ["read", "write", "analyze", "communicate"],
            "trust_level": "verified",
            "estimated_credentials": [
                {
                    "type": "api_key",
                    "name": "openai_api_key",
                    "label": "OpenAI API Key",
                    "description": "Required for advanced AI writing capabilities",
                    "required": true
                }
            ]
        }
        """
        # Use LLM with structured output to generate comprehensive plan
        # Include justifications for each component
        pass
    
    async def modify_plan(
        self,
        current_plan: Dict[str, Any],
        modifications: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Applies user modifications to the plan.
        
        Modifications can include:
        - Add/remove tools
        - Modify sub-agents
        - Change descriptions
        - Adjust capabilities
        """
        # Apply modifications
        # Re-validate plan
        # Return updated plan
        pass
```

#### 3.2 Database Schema (Updated with Workflow Support)

**New Table: Agent Creation Workflows**
```sql
-- Tracks the interactive workflow state
CREATE TABLE agent_workflows (
    workflow_id VARCHAR(255) PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    state VARCHAR(50) NOT NULL,  -- initial_request, plan_generated, plan_approved, etc.
    original_prompt TEXT NOT NULL,
    plan_json JSONB,  -- Current plan (may be modified)
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    agent_id VARCHAR(255) REFERENCES dynamic_agents(agent_id),  -- Set when agent created
    FOREIGN KEY (user_id) REFERENCES users(user_id)  -- If you have users table
);

CREATE INDEX idx_agent_workflows_user_id ON agent_workflows(user_id);
CREATE INDEX idx_agent_workflows_state ON agent_workflows(state);
```

**Updated: dynamic_agents table**
```sql
-- Add workflow reference
ALTER TABLE dynamic_agents ADD COLUMN workflow_id VARCHAR(255) REFERENCES agent_workflows(workflow_id);
```

#### 3.3 Database Schema (Main Tables)

```sql
-- services/intellibooks_db/database/schema.sql

-- Main agents table with all configuration
CREATE TABLE dynamic_agents (
    agent_id VARCHAR(255) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    version VARCHAR(50) DEFAULT '1.0.0',
    trust_level VARCHAR(50) NOT NULL,
    
    -- System prompt (generated or user-provided)
    system_prompt TEXT NOT NULL,
    
    -- LLM configuration
    llm_provider VARCHAR(50) NOT NULL,  -- openai, anthropic, openrouter
    llm_model VARCHAR(255) NOT NULL,
    llm_temperature FLOAT DEFAULT 0.7,
    llm_max_tokens INTEGER DEFAULT 4096,
    
    -- Agent capabilities
    capabilities JSONB NOT NULL DEFAULT '[]',  -- ["read", "write", "execute", etc.]
    
    -- Memory configuration
    enable_memory BOOLEAN DEFAULT false,
    memory_backend_type VARCHAR(50),  -- filesystem, state, composite, null
    
    -- Status and metadata
    status VARCHAR(50) DEFAULT 'active',  -- active, paused, deleted, pending_credentials
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_by VARCHAR(255) NOT NULL,
    last_used_at TIMESTAMP,
    execution_count INTEGER DEFAULT 0,
    
    -- Additional metadata
    metadata JSONB DEFAULT '{}',
    
    -- Full config backup (for complex nested structures)
    full_config_json JSONB  -- Complete agent config as backup
);

-- Agent skills with full details
CREATE TABLE agent_skills (
    agent_id VARCHAR(255) REFERENCES dynamic_agents(agent_id) ON DELETE CASCADE,
    skill_name VARCHAR(255) NOT NULL,
    skill_description TEXT,
    confidence_score FLOAT DEFAULT 0.8 CHECK (confidence_score >= 0.0 AND confidence_score <= 1.0),
    input_types JSONB DEFAULT '[]',  -- ["text/plain", "application/json", etc.]
    output_types JSONB DEFAULT '[]',
    PRIMARY KEY (agent_id, skill_name)
);

-- Agent tools (MCP tools, custom tools)
CREATE TABLE agent_tools (
    agent_id VARCHAR(255) REFERENCES dynamic_agents(agent_id) ON DELETE CASCADE,
    tool_name VARCHAR(255) NOT NULL,
    tool_type VARCHAR(50) NOT NULL,  -- mcp, custom, filesystem
    tool_server VARCHAR(255),  -- For MCP tools: which server (gmail, github, etc.)
    tool_description TEXT,
    requires_credentials BOOLEAN DEFAULT false,
    PRIMARY KEY (agent_id, tool_name)
);

-- Sub-agents configuration (stored as JSONB for flexibility)
CREATE TABLE agent_subagents (
    agent_id VARCHAR(255) REFERENCES dynamic_agents(agent_id) ON DELETE CASCADE,
    subagent_index INTEGER NOT NULL,  -- Order of sub-agent
    subagent_config JSONB NOT NULL,  -- {name, description, system_prompt, tools: []}
    PRIMARY KEY (agent_id, subagent_index)
);

-- Agent credentials (encrypted storage)
-- Supports multi-user: same agent can have different credentials per user
CREATE TABLE agent_credentials (
    agent_id VARCHAR(255) REFERENCES dynamic_agents(agent_id) ON DELETE CASCADE,
    user_id VARCHAR(255) NOT NULL,  -- User who owns these credentials
    credential_type VARCHAR(100) NOT NULL,  -- smtp, api_key, oauth_token, etc.
    credential_name VARCHAR(255) NOT NULL,  -- smtp_host, api_key, etc.
    credential_value_encrypted TEXT NOT NULL,  -- Encrypted value
    encryption_key_id VARCHAR(255),  -- Reference to encryption key used
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (agent_id, user_id, credential_type, credential_name)
);

-- User-Agent mappings (tracks which users can use which agents)
CREATE TABLE user_agent_mappings (
    user_id VARCHAR(255) NOT NULL,
    agent_id VARCHAR(255) REFERENCES dynamic_agents(agent_id) ON DELETE CASCADE,
    is_owner BOOLEAN DEFAULT false,  -- true if user created the agent
    has_custom_credentials BOOLEAN DEFAULT false,  -- true if user provided their own creds
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, agent_id)
);

CREATE INDEX idx_user_agent_mappings_user_id ON user_agent_mappings(user_id);
CREATE INDEX idx_user_agent_mappings_agent_id ON user_agent_mappings(agent_id);

-- Agent credential requirements (what credentials are needed)
CREATE TABLE agent_credential_requirements (
    agent_id VARCHAR(255) REFERENCES dynamic_agents(agent_id) ON DELETE CASCADE,
    requirement_type VARCHAR(100) NOT NULL,  -- smtp, api_key, oauth, etc.
    requirement_name VARCHAR(255) NOT NULL,  -- smtp_host, smtp_port, api_key, etc.
    requirement_label VARCHAR(255),  -- User-friendly label: "SMTP Host"
    requirement_description TEXT,  -- Help text for user
    is_required BOOLEAN DEFAULT true,
    is_sensitive BOOLEAN DEFAULT true,  -- Should be encrypted
    input_type VARCHAR(50) DEFAULT 'text',  -- text, password, email, url, etc.
    validation_regex VARCHAR(255),  -- Optional validation pattern
    PRIMARY KEY (agent_id, requirement_type, requirement_name)
);

-- Indexes for performance
CREATE INDEX idx_dynamic_agents_created_by ON dynamic_agents(created_by);
CREATE INDEX idx_dynamic_agents_status ON dynamic_agents(status);
CREATE INDEX idx_dynamic_agents_last_used ON dynamic_agents(last_used_at);
CREATE INDEX idx_agent_tools_agent_id ON agent_tools(agent_id);
CREATE INDEX idx_agent_credentials_agent_id ON agent_credentials(agent_id);
CREATE INDEX idx_agent_credentials_user_id ON agent_credentials(user_id);

-- Function to find similar agents (for reuse detection)
-- This helps match agents by their tool and sub-agent configuration
CREATE OR REPLACE FUNCTION find_similar_agents(
    p_tools JSONB,
    p_capabilities JSONB,
    p_trust_level VARCHAR(50)
) RETURNS TABLE (
    agent_id VARCHAR(255),
    name VARCHAR(255),
    tools_match BOOLEAN,
    sub_agents_match BOOLEAN,
    match_score INTEGER
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        da.agent_id,
        da.name,
        -- Check if tools match (same set, order doesn't matter)
        (SELECT COUNT(*) FROM agent_tools WHERE agent_id = da.agent_id) = 
        (SELECT COUNT(*) FROM jsonb_array_elements_text(p_tools)) AS tools_match,
        -- Sub-agents match would need more complex logic
        true AS sub_agents_match,  -- Simplified for now
        -- Calculate match score
        CASE 
            WHEN da.capabilities @> p_capabilities AND da.trust_level = p_trust_level THEN 100
            WHEN da.capabilities @> p_capabilities THEN 80
            ELSE 50
        END AS match_score
    FROM dynamic_agents da
    WHERE da.status = 'active'
    AND da.capabilities @> p_capabilities  -- Contains all required capabilities
    AND da.trust_level = p_trust_level
    ORDER BY match_score DESC
    LIMIT 10;
END;
$$ LANGUAGE plpgsql;
```

**Schema Notes:**
- `system_prompt` is stored as TEXT (can be long)
- Skills include full details (description, confidence, input/output types)
- Tools include type and server information for MCP tools
- Sub-agents stored as JSONB (flexible structure: `{name, description, system_prompt, tools: []}`)
- **Credentials support multi-user**: `user_id` column allows same agent to have different credentials per user
- **User-Agent mappings**: Track which users can use which agents (for reuse scenarios)
- Credential requirements tracked separately (what the agent needs)
- PostgreSQL function `find_similar_agents()` helps match agents by configuration

#### 3.4 API Endpoints (Interactive Workflow)

**Agent Creation Workflow API:**
```python
# services/agent-factory/src/main.py

# ============================================
# Step 1: Initial Request & Plan Generation
# ============================================

@app.post("/api/workflows/create")
async def create_workflow(
    request: CreateWorkflowRequest,
    user_id: str = Depends(get_current_user),
):
    """
    Step 1: User requests agent creation.
    
    Request:
    {
        "prompt": "Create an agent for RFP drafting"
    }
    
    Returns:
    {
        "workflow_id": "uuid",
        "state": "plan_generated",
        "plan": {
            "name": "RFP Drafting Agent",
            "description": "...",
            "tools": [...],
            "sub_agents": [...],
            "capabilities": [...],
            "trust_level": "verified"
        }
    }
    """

# ============================================
# Step 2: Get Proposed Plan
# ============================================

@app.get("/api/workflows/{workflow_id}/plan")
async def get_proposed_plan(workflow_id: str):
    """
    Step 2: Retrieve the proposed plan for user review.
    
    Returns the complete plan with all details.
    """

# ============================================
# Step 3: Modify Plan
# ============================================

@app.post("/api/workflows/{workflow_id}/modify")
async def modify_plan(
    workflow_id: str,
    modifications: PlanModificationRequest,
    user_id: str = Depends(get_current_user),
):
    """
    Step 3: User requests modifications to the plan.
    
    Request:
    {
        "remove_tools": ["tool1"],
        "add_tools": ["tool2"],
        "modify_sub_agents": [
            {
                "name": "research-assistant",
                "changes": {
                    "description": "New description",
                    "add_tools": ["new_tool"]
                }
            }
        ],
        "change_description": "Updated description",
        "change_name": "New Agent Name"
    }
    
    Returns:
    {
        "workflow_id": "...",
        "state": "plan_generated",
        "plan": {...}  # Updated plan
    }
    """

# ============================================
# Step 4: Approve Plan
# ============================================

@app.post("/api/workflows/{workflow_id}/approve")
async def approve_plan(
    workflow_id: str,
    user_id: str = Depends(get_current_user),
):
    """
    Step 4: User approves the plan.
    
    Returns:
    {
        "workflow_id": "...",
        "state": "plan_approved",
        "credential_requirements": [
            {
                "type": "api_key",
                "name": "openai_api_key",
                "label": "OpenAI API Key",
                "description": "Required for AI capabilities",
                "required": true,
                "input_type": "password"
            }
        ],
        "oauth_providers_needed": ["gmail"],
        "has_existing_oauth": {
            "gmail": false  # User needs to connect
        }
    }
    """

# ============================================
# Step 5: Provide Credentials
# ============================================

@app.post("/api/workflows/{workflow_id}/credentials")
async def provide_credentials(
    workflow_id: str,
    credentials: Dict[str, Any],
    user_id: str = Depends(get_current_user),
):
    """
    Step 5: User provides required credentials.
    
    Request:
    {
        "api_key": {
            "openai_api_key": "sk-..."
        },
        "smtp": {
            "smtp_host": "smtp.gmail.com",
            "smtp_port": "587",
            "smtp_username": "user@example.com",
            "smtp_password": "password"
        }
    }
    
    Returns:
    {
        "workflow_id": "...",
        "state": "credentials_collected",
        "missing_requirements": [],
        "ready_to_create": true
    }
    """

# ============================================
# Step 6: Create Agent
# ============================================

@app.post("/api/workflows/{workflow_id}/create-agent")
async def create_agent_from_workflow(
    workflow_id: str,
    user_id: str = Depends(get_current_user),
):
    """
    Step 6: Create the agent after approval and credentials.
    OR reuse existing similar agent with user's credentials.
    
    Returns:
    {
        "agent_id": "uuid",
        "workflow_id": "...",
        "state": "active",
        "status": "created" | "reused",
        "reused_existing": false,  # true if reused existing agent
        "original_agent_id": null,  # If reused, the original agent ID
        "agent": {
            "name": "RFP Drafting Agent",
            "description": "...",
            "tools_count": 5,
            "sub_agents_count": 2
        },
        "message": "Agent created successfully" | "Reusing existing agent with your credentials"
    }
    """

# ============================================
# Workflow Status & Management
# ============================================

@app.get("/api/workflows/{workflow_id}/status")
async def get_workflow_status(workflow_id: str):
    """
    Get current status of workflow.
    
    Returns current state, plan, and progress.
    """

@app.get("/api/workflows")
async def list_user_workflows(
    user_id: str = Depends(get_current_user),
    status: Optional[str] = None,
):
    """
    List all workflows for the user.
    Filter by status if provided.
    """

@app.delete("/api/workflows/{workflow_id}")
async def cancel_workflow(
    workflow_id: str,
    user_id: str = Depends(get_current_user),
):
    """
    Cancel a workflow (before agent creation).
    """

# ============================================
# Agent Management (After Creation)
# ============================================

@app.get("/api/agents")
async def list_user_agents(
    user_id: str = Depends(get_current_user),
):
    """
    List all agents available to the user.
    Includes:
    - Agents created by the user (is_owner = true)
    - Agents reused by the user (has_custom_credentials = true)
    
    Used in UI to show available agents.
    
    Returns:
    {
        "agents": [
            {
                "agent_id": "...",
                "name": "RFP Drafting Agent",
                "description": "...",
                "status": "active",
                "created_at": "...",
                "created_by": "user-123",  # Original creator
                "is_owner": true,  # true if user created it
                "is_reused": false,  # true if user reused existing agent
                "execution_count": 10
            }
        ]
    }
    """

@app.post("/api/agents/{agent_id}/execute")
async def execute_agent(
    agent_id: str,
    request: ExecuteAgentRequest,
    user_id: str = Depends(get_current_user),
):
    """
    Execute a task with a specific dynamic agent.
    Uses user's specific credentials if available.
    
    Request:
    {
        "task": "Draft an RFP for cloud migration services",
        "context": {...}
    }
    
    Logic:
    1. Verify user has access to agent (check user_agent_mappings)
    2. Load user's credentials for this agent
    3. Inject credentials into tools
    4. Execute agent with user context
    """

@app.get("/api/agents/{agent_id}")
async def get_agent_details(agent_id: str):
    """
    Get full details of an agent.
    """

@app.post("/api/agents/{agent_id}/pause")
async def pause_agent(agent_id: str):
    """
    Pause agent (stop accepting new tasks).
    """

@app.delete("/api/agents/{agent_id}")
async def delete_agent(agent_id: str):
    """
    Delete agent and cleanup resources.
    """
```

---

### Phase 2: Interactive Workflow Orchestration

#### 2.1 Agent Creation Workflow States

```python
# services/agent-factory/src/workflow.py

from enum import Enum

class AgentCreationState(str, Enum):
    """States in the agent creation workflow."""
    INITIAL_REQUEST = "initial_request"  # User just made request
    PLAN_GENERATED = "plan_generated"  # Plan created, waiting for review
    PLAN_MODIFICATION = "plan_modification"  # User requested changes
    PLAN_APPROVED = "plan_approved"  # User approved, waiting for credentials
    CREDENTIALS_COLLECTED = "credentials_collected"  # Credentials provided
    CREATION_IN_PROGRESS = "creation_in_progress"  # Creating agent
    ACTIVE = "active"  # Agent created and ready
    FAILED = "failed"  # Creation failed
```

#### 2.2 Workflow Service with State Management

```python
# services/agent-factory/src/workflow.py

class AgentCreationWorkflow:
    """
    Orchestrates the interactive agent creation workflow with approval gates.
    """
    
    async def step1_analyze_request(
        self,
        user_prompt: str,
        user_id: str,
    ) -> Dict[str, Any]:
        """
        Step 1: Analyze user request and generate initial plan.
        Also checks for existing similar agents that can be reused.
        
        Args:
            user_prompt: Natural language request (e.g., "Create an agent for RFP drafting")
            user_id: User making the request
        
        Returns:
            {
                "workflow_id": "uuid",
                "state": "plan_generated" | "existing_agent_found",
                "plan": {
                    "name": "RFP Drafting Agent",
                    "description": "Agent that helps draft Request for Proposals...",
                    "tools": [...],
                    "sub_agents": [...],
                    "capabilities": ["read", "write", "analyze"],
                    "trust_level": "verified",
                    "estimated_credentials_needed": [...]
                },
                "existing_agent": {  # If similar agent found
                    "agent_id": "agent-123",
                    "name": "RFP Drafting Agent",
                    "tools_match": true,
                    "sub_agents_match": true,
                    "can_reuse": true,
                    "needs_user_credentials": true  # If user needs to provide their own creds
                }
            }
        """
        # Use LLM to analyze request and generate comprehensive plan
        # Check for existing similar agents
        # Store workflow state in database
        pass
    
    async def find_similar_agent(
        self,
        plan: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        """
        Finds existing agents that match the proposed plan.
        
        Matching criteria:
        - Same tools (order doesn't matter)
        - Same sub-agents structure (name, tools)
        - Same capabilities
        - Same trust level
        
        Returns:
            {
                "agent_id": "...",
                "name": "...",
                "tools_match": true,
                "sub_agents_match": true,
                "created_by": "user-123",  # Original creator
                "can_reuse": true,
                "needs_user_credentials": true  # If credentials are user-specific
            }
            or None if no match found
        """
        # Query database for agents with matching:
        # - Tool set (same tools)
        # - Sub-agent structure
        # - Capabilities
        # Return best match if found
        pass
    
    async def step2_propose_plan(
        self,
        workflow_id: str,
    ) -> Dict[str, Any]:
        """
        Step 2: Retrieve and present plan to user.
        
        Returns the generated plan for user review.
        """
        # Load plan from database
        # Return formatted plan
        pass
    
    async def step3_modify_plan(
        self,
        workflow_id: str,
        modifications: Dict[str, Any],
        user_id: str,
    ) -> Dict[str, Any]:
        """
        Step 3: Apply user modifications to the plan.
        
        Args:
            workflow_id: Workflow identifier
            modifications: {
                "remove_tools": ["tool1"],
                "add_tools": ["tool2"],
                "modify_sub_agents": [
                    {
                        "name": "research-assistant",
                        "changes": {
                            "description": "New description",
                            "add_tools": ["new_tool"]
                        }
                    }
                ],
                "change_description": "Updated description",
                "change_name": "New Agent Name"
            }
            user_id: User making modifications
        
        Returns:
            Updated plan with modifications applied
        """
        # Load current plan
        # Apply modifications
        # Re-validate plan
        # Save updated plan
        # Return updated plan
        pass
    
    async def step4_approve_plan(
        self,
        workflow_id: str,
        user_id: str,
    ) -> Dict[str, Any]:
        """
        Step 4: User approves the plan.
        
        Args:
            workflow_id: Workflow identifier
            user_id: User approving
        
        Returns:
            {
                "workflow_id": "...",
                "state": "plan_approved",
                "credential_requirements": [...],
                "oauth_providers_needed": ["gmail"],
                "has_existing_oauth": {"gmail": true}
            }
        """
        # Mark plan as approved
        # Identify credential requirements
        # Check for existing OAuth connections
        # Return credential requirements
        pass
    
    async def step5_collect_credentials(
        self,
        workflow_id: str,
        credentials: Dict[str, Any],
        user_id: str,
    ) -> Dict[str, Any]:
        """
        Step 5: Store user-provided credentials.
        
        Args:
            workflow_id: Workflow identifier
            credentials: {
                "api_key": {
                    "openai_api_key": "sk-..."
                },
                "smtp": {
                    "smtp_host": "smtp.gmail.com",
                    "smtp_port": "587",
                    "smtp_username": "user@example.com",
                    "smtp_password": "password"
                }
            }
            user_id: User providing credentials
        
        Returns:
            {
                "workflow_id": "...",
                "state": "credentials_collected",
                "missing_requirements": [],  # If any still missing
                "ready_to_create": true
            }
        """
        # Validate credentials
        # Encrypt and store
        # Check if all requirements met
        # Return status
        pass
    
    async def step6_create_agent(
        self,
        workflow_id: str,
        user_id: str,
    ) -> Dict[str, Any]:
        """
        Step 6: Create the agent with all components.
        OR reuse existing similar agent with user's credentials.
        
        Logic:
        1. Load approved plan from workflow
        2. Check if similar agent already exists (using AgentMatcher)
        3. If similar agent found (match_score >= 90):
           a. Store user's credentials (linked to user_id and agent_id)
           b. Create user-agent mapping (user can use this agent)
           c. Return existing agent_id (reuse scenario)
        4. If no similar agent:
           a. Load credentials
           b. Create tools (with credentials injected)
           c. Create sub-agents
           d. Create main Deep Agent
           e. Wrap in DynamicDeepAgent
           f. Store in database
           g. Register in registry
           h. Return new agent_id
        
        Args:
            workflow_id: Workflow identifier
            user_id: User creating agent
        
        Returns:
            {
                "agent_id": "uuid",
                "workflow_id": "...",
                "state": "active",
                "status": "created" | "reused",
                "agent_info": {...},
                "reused_existing": false,  # true if reused existing agent
                "original_agent_id": null,  # If reused, the original agent ID
                "message": "Agent created successfully" | "Reusing existing agent with your credentials"
            }
        """
        # Load approved plan
        workflow = await db.fetch_one(
            "SELECT * FROM agent_workflows WHERE workflow_id = :id",
            {"id": workflow_id}
        )
        plan = json.loads(workflow["plan_json"])
        
        # Check for similar agent
        agent_matcher = AgentMatcher()
        existing_agent = await agent_matcher.find_matching_agent(plan)
        
        if existing_agent and existing_agent.get("match_score", 0) >= 90:
            # Reuse existing agent
            reuse_manager = AgentReuseManager()
            
            # Load user's credentials from workflow
            credentials = await self._load_workflow_credentials(workflow_id)
            
            # Store user's credentials for this agent
            await reuse_manager.reuse_existing_agent(
                existing_agent_id=existing_agent["agent_id"],
                user_id=user_id,
                credentials=credentials,
            )
            
            # Update workflow
            await db.execute(
                """
                UPDATE agent_workflows 
                SET agent_id = :agent_id, state = 'active'
                WHERE workflow_id = :workflow_id
                """,
                {
                    "agent_id": existing_agent["agent_id"],
                    "workflow_id": workflow_id,
                }
            )
            
            return {
                "agent_id": existing_agent["agent_id"],
                "workflow_id": workflow_id,
                "state": "active",
                "status": "reused",
                "reused_existing": True,
                "original_agent_id": existing_agent["agent_id"],
                "message": f"Reusing existing agent '{existing_agent['name']}' with your credentials",
            }
        else:
            # Create new agent
            # Load credentials
            # Create tools (with credentials injected)
            # Create sub-agents
            # Create main Deep Agent
            # Wrap in DynamicDeepAgent
            # Store in database
            # Register in registry
            # Return new agent_id
            pass
    
    async def get_workflow_status(
        self,
        workflow_id: str,
    ) -> Dict[str, Any]:
        """
        Get current status of workflow.
        
        Returns current state and plan/agent info.
        """
        pass
```

#### 2.2 Credentials Management

**A. Credential Collection Flow**

```python
# services/agent-factory/src/credentials.py

class CredentialManager:
    """
    Manages agent credentials securely.
    """
    
    async def collect_credentials(
        self,
        agent_id: str,
        requirements: List[Dict[str, Any]],
        user_id: str,
    ) -> Dict[str, str]:
        """
        Collects credentials from user.
        
        For OAuth-based tools (Gmail, GitHub):
        - Check if user has Nango connection
        - If yes, use existing OAuth token
        - If no, prompt user to connect via Integrations
        
        For API keys / SMTP:
        - Prompt user for credentials via API
        - Store encrypted in database
        """
    
    async def store_credentials(
        self,
        agent_id: str,
        credentials: Dict[str, Dict[str, str]],  # {type: {name: value}}
        encryption_key: str,
    ) -> None:
        """
        Stores credentials encrypted in database.
        
        Structure:
        {
            "smtp": {
                "smtp_host": "smtp.gmail.com",
                "smtp_port": "587",
                "smtp_username": "user@example.com",
                "smtp_password": "encrypted_value"
            },
            "api_key": {
                "sendgrid_api_key": "encrypted_value"
            }
        }
        """
    
    async def get_credentials(
        self,
        agent_id: str,
        credential_type: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Retrieves and decrypts credentials for agent.
        Returns decrypted credentials ready for use.
        """
    
    async def check_oauth_connection(
        self,
        user_id: str,
        provider: str,  # "gmail", "github", etc.
    ) -> bool:
        """
        Checks if user has OAuth connection via Nango.
        Returns True if connection exists.
        """
```

**B. Credential Requirements Detection**

```python
# Map tools to credential requirements
TOOL_CREDENTIAL_MAP = {
    "send_email": {
        "type": "smtp",
        "requirements": [
            {"name": "smtp_host", "label": "SMTP Server", "required": True},
            {"name": "smtp_port", "label": "SMTP Port", "required": True},
            {"name": "smtp_username", "label": "Email Address", "required": True},
            {"name": "smtp_password", "label": "Email Password", "required": True, "sensitive": True},
        ]
    },
    "send_email_via_sendgrid": {
        "type": "api_key",
        "requirements": [
            {"name": "sendgrid_api_key", "label": "SendGrid API Key", "required": True, "sensitive": True},
        ]
    },
    "get_gmail_messages": {
        "type": "oauth",
        "provider": "gmail",
        "requirements": [
            {"name": "nango_connection", "label": "Gmail Connection", "required": True, "oauth": True},
        ]
    },
    "send_gmail": {
        "type": "oauth",
        "provider": "gmail",
        "requirements": [
            {"name": "nango_connection", "label": "Gmail Connection", "required": True, "oauth": True},
        ]
    },
}
```

**C. API Endpoints for Credentials**

```python
# services/agent-factory/src/main.py

@app.post("/api/agents/{agent_id}/credentials/collect")
async def collect_agent_credentials(
    agent_id: str,
    credentials: Dict[str, Any],
    user_id: str = Depends(get_current_user),
):
    """
    Endpoint for user to provide credentials.
    
    Request body:
    {
        "smtp": {
            "smtp_host": "smtp.gmail.com",
            "smtp_port": "587",
            "smtp_username": "user@example.com",
            "smtp_password": "password123"
        }
    }
    
    Returns:
    {
        "success": true,
        "message": "Credentials stored successfully",
        "missing_requirements": []  # If any still missing
    }
    """

@app.get("/api/agents/{agent_id}/credentials/requirements")
async def get_credential_requirements(agent_id: str):
    """
    Returns what credentials are needed for this agent.
    
    Response:
    {
        "requirements": [
            {
                "type": "smtp",
                "name": "smtp_host",
                "label": "SMTP Server Host",
                "description": "Your email server hostname",
                "required": true,
                "input_type": "text"
            },
            ...
        ],
        "oauth_providers": ["gmail"],  # If OAuth needed
        "has_oauth_connections": {
            "gmail": true,  # Check if user already connected
            "github": false
        }
    }
    """
```

#### 2.3 Agent Reuse Detection

```python
# services/agent-factory/src/agent_matcher.py

class AgentMatcher:
    """
    Matches proposed agent plans with existing agents for reuse.
    """
    
    async def find_matching_agent(
        self,
        plan: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        """
        Finds existing agents that match the proposed plan.
        
        Matching algorithm:
        1. Extract tool set from plan (normalized, sorted)
        2. Extract sub-agent structure (names, tools)
        3. Extract capabilities and trust level
        4. Query database for agents with:
           - Same tool set (set equality, not order)
           - Same sub-agent structure
           - Same capabilities
           - Same trust level
        5. Return best match (highest match score)
        
        Returns:
            {
                "agent_id": "agent-123",
                "name": "RFP Drafting Agent",
                "created_by": "user-456",
                "tools_match": true,
                "sub_agents_match": true,
                "match_score": 100,  # 0-100
                "can_reuse": true,
                "needs_user_credentials": true,  # If credentials are user-specific
                "existing_tools": ["tool1", "tool2", ...],
                "existing_sub_agents": [...]
            }
            or None if no good match
        """
        # Normalize tool set (sort, remove duplicates)
        plan_tools = sorted(set([t["name"] for t in plan["tools"]]))
        
        # Normalize sub-agents (extract structure)
        plan_subagents = [
            {
                "name": sa["name"],
                "tools": sorted(set(sa["tools"]))
            }
            for sa in plan.get("sub_agents", [])
        ]
        
        # Query database for similar agents
        # Use PostgreSQL function or Python matching logic
        pass
    
    def calculate_match_score(
        self,
        existing_agent: Dict[str, Any],
        plan: Dict[str, Any],
    ) -> int:
        """
        Calculates how well an existing agent matches the plan.
        
        Score components:
        - Tools match: 40 points (all tools match)
        - Sub-agents match: 30 points (same structure)
        - Capabilities match: 20 points
        - Trust level match: 10 points
        
        Returns score 0-100
        """
        score = 0
        
        # Tools match
        existing_tools = set(existing_agent.get("tools", []))
        plan_tools = set([t["name"] for t in plan["tools"]])
        if existing_tools == plan_tools:
            score += 40
        
        # Sub-agents match
        existing_subagents = existing_agent.get("sub_agents", [])
        plan_subagents = plan.get("sub_agents", [])
        if self._subagents_match(existing_subagents, plan_subagents):
            score += 30
        
        # Capabilities match
        existing_caps = set(existing_agent.get("capabilities", []))
        plan_caps = set(plan.get("capabilities", []))
        if existing_caps == plan_caps:
            score += 20
        
        # Trust level match
        if existing_agent.get("trust_level") == plan.get("trust_level"):
            score += 10
        
        return score
    
    def _subagents_match(
        self,
        existing: List[Dict],
        proposed: List[Dict],
    ) -> bool:
        """Check if sub-agent structures match."""
        if len(existing) != len(proposed):
            return False
        
        # Normalize both
        existing_norm = [
            {"name": sa["name"], "tools": sorted(set(sa.get("tools", [])))}
            for sa in existing
        ]
        proposed_norm = [
            {"name": sa["name"], "tools": sorted(set(sa.get("tools", [])))}
            for sa in proposed
        ]
        
        # Sort by name for comparison
        existing_norm.sort(key=lambda x: x["name"])
        proposed_norm.sort(key=lambda x: x["name"])
        
        return existing_norm == proposed_norm
```

#### 2.4 Tool Discovery & Integration

```python
# services/agent-factory/src/tool_manager.py

class ToolManager:
    """
    Manages available tools for dynamic agents.
    """
    
    async def get_available_tools(self) -> List[Dict]:
        """
        Fetches tools from:
        - MCP Gateway (Gmail, GitHub, Zoho, etc.)
        - Custom tools (knowledge_search, etc.)
        - Filesystem tools (auto-added by Deep Agents)
        """
    
    async def validate_tools(self, tool_names: List[str]) -> List[str]:
        """
        Validates that requested tools exist and are available.
        """
```

---

### Phase 3: Integration Points

#### 3.1 Agent Registry Integration

```python
# Register created agents in the registry
registry = AgentRegistry()
await registry.register(dynamic_agent, endpoint=f"/api/agents/{agent_id}/execute")
```

#### 3.2 BaseAgent Framework Integration

- All dynamic agents extend `BaseAgent`
- Have Identity Cards and DNA Blueprints
- Support standard `execute()` interface
- Compatible with existing agent discovery

#### 3.3 Memory & Persistence

- Use existing memory backends (FilesystemBackend, StateBackend)
- Persist agent configs to PostgreSQL
- Support agent state restoration on restart

---

## 4. Technical Implementation Details

### 4.1 Deep Agent Creation Pattern

Based on existing ResearchAgent pattern:

```python
from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend

# 1. Build tools list
tools = [
    knowledge_search,  # Custom RAG tool
    get_gmail_messages,  # MCP tool
    get_github_repos,  # MCP tool
    # Filesystem tools auto-added by Deep Agents
]

# 2. Setup middleware
middleware = [
    GuardrailsMiddleware(...),
    ComplianceMiddleware(...),
]

# 3. Configure backend (optional)
backend = FilesystemBackend if enable_memory else None

# 4. Create Deep Agent
deep_agent = create_deep_agent(
    model=llm_model,
    tools=tools,
    system_prompt=generated_prompt,
    middleware=middleware,
    backend=backend,
)

# 5. Wrap in DynamicDeepAgent
dynamic_agent = DynamicDeepAgent(
    agent_config=config,
    deep_agent_instance=deep_agent,
    llm_config=llm_config,
)
```

### 4.2 System Prompt Generation & Storage

```python
# services/agent-factory/src/prompt_generator.py

def generate_system_prompt(agent_config: AgentIdentity) -> str:
    """
    Generates comprehensive system prompt from agent config.
    
    Includes:
    - Agent identity and purpose
    - Available skills
    - Available tools (with descriptions)
    - Trust level and capabilities
    - Usage guidelines
    
    This generated prompt is stored in database.system_prompt column.
    """
    skills_text = "\n".join([f"- {s.name}: {s.description}" for s in agent_config.skills])
    tools_text = "\n".join([f"- {t}: {get_tool_description(t)}" for t in agent_config.tools])
    
    prompt = f"""You are {agent_config.name}, an AI agent created to help with specific tasks.

Your Purpose: {agent_config.description}

Your Skills:
{skills_text}

Available Tools:
{tools_text}

Trust Level: {agent_config.trust_level}
Capabilities: {', '.join([c.value for c in agent_config.capabilities])}

Guidelines:
1. Use your tools effectively to accomplish tasks
2. Explain your reasoning
3. Respect your trust level
4. Provide clear, structured responses
"""
    
    # Store in database
    # UPDATE dynamic_agents SET system_prompt = ? WHERE agent_id = ?
    
    return prompt
```

### 4.3 Sub-Agents Configuration & Storage

```python
# services/agent-factory/src/subagent_manager.py

class SubAgentManager:
    """
    Manages sub-agents configuration for dynamic agents.
    """
    
    def create_subagent_config(
        self,
        name: str,
        description: str,
        system_prompt: str,
        tools: List[str],
    ) -> Dict[str, Any]:
        """
        Creates sub-agent configuration dict.
        
        Returns:
        {
            "name": "deep-researcher",
            "description": "Specialized agent for deep research",
            "system_prompt": "You are a specialized...",
            "tools": ["knowledge_search", "query_knowledge_base"]
        }
        """
        return {
            "name": name,
            "description": description,
            "system_prompt": system_prompt,
            "tools": tools,
        }
    
    async def store_subagents(
        self,
        agent_id: str,
        subagents: List[Dict[str, Any]],
    ) -> None:
        """
        Stores sub-agents in database.
        
        Each sub-agent stored as JSONB in agent_subagents table:
        INSERT INTO agent_subagents (agent_id, subagent_index, subagent_config)
        VALUES (?, ?, ?)
        """
        for index, subagent in enumerate(subagents):
            await db.execute(
                """
                INSERT INTO agent_subagents (agent_id, subagent_index, subagent_config)
                VALUES (:agent_id, :index, :config)
                """,
                {
                    "agent_id": agent_id,
                    "index": index,
                    "config": json.dumps(subagent),
                }
            )
    
    async def load_subagents(
        self,
        agent_id: str,
    ) -> List[Dict[str, Any]]:
        """
        Loads sub-agents from database.
        
        Returns list of sub-agent configs ready for create_deep_agent().
        """
        rows = await db.fetch_all(
            """
            SELECT subagent_config
            FROM agent_subagents
            WHERE agent_id = :agent_id
            ORDER BY subagent_index
            """,
            {"agent_id": agent_id}
        )
        
        return [json.loads(row["subagent_config"]) for row in rows]
```

### 4.4 Skills & Tools Storage

```python
# services/agent-factory/src/storage.py

async def store_agent_skills(
    agent_id: str,
    skills: List[Skill],
) -> None:
    """
    Stores agent skills in agent_skills table.
    
    Each skill includes:
    - skill_name
    - skill_description
    - confidence_score
    - input_types (JSONB array)
    - output_types (JSONB array)
    """
    for skill in skills:
        await db.execute(
            """
            INSERT INTO agent_skills 
            (agent_id, skill_name, skill_description, confidence_score, input_types, output_types)
            VALUES (:agent_id, :name, :desc, :confidence, :input_types, :output_types)
            """,
            {
                "agent_id": agent_id,
                "name": skill.name,
                "desc": skill.description,
                "confidence": skill.confidence_score,
                "input_types": json.dumps(skill.input_types),
                "output_types": json.dumps(skill.output_types),
            }
        )

async def store_agent_tools(
    agent_id: str,
    tools: List[str],
    tool_manager: ToolManager,
) -> None:
    """
    Stores agent tools in agent_tools table.
    
    For each tool:
    - Determines tool_type (mcp, custom, filesystem)
    - Extracts tool_server for MCP tools
    - Checks if requires_credentials
    """
    available_tools = await tool_manager.get_available_tools()
    tool_map = {t["name"]: t for t in available_tools}
    
    for tool_name in tools:
        tool_info = tool_map.get(tool_name, {})
        
        # Determine tool type
        if tool_name.startswith("get_") or tool_name.startswith("list_"):
            # MCP tool
            tool_type = "mcp"
            tool_server = tool_info.get("server", "unknown")
            requires_creds = tool_info.get("requires_credentials", False)
        elif tool_name in ["ls", "read_file", "write_file", "edit_file", "glob", "grep", "execute"]:
            # Filesystem tool (auto-added by Deep Agents)
            tool_type = "filesystem"
            tool_server = None
            requires_creds = False
        else:
            # Custom tool
            tool_type = "custom"
            tool_server = None
            requires_creds = False
        
        await db.execute(
            """
            INSERT INTO agent_tools 
            (agent_id, tool_name, tool_type, tool_server, tool_description, requires_credentials)
            VALUES (:agent_id, :name, :type, :server, :desc, :requires_creds)
            """,
            {
                "agent_id": agent_id,
                "name": tool_name,
                "type": tool_type,
                "server": tool_server,
                "desc": tool_info.get("description", ""),
                "requires_creds": requires_creds,
            }
        )
```

### 4.5 Agent Reuse Logic

```python
# services/agent-factory/src/agent_reuse.py

class AgentReuseManager:
    """
    Manages reuse of existing agents with user-specific credentials.
    """
    
    async def reuse_existing_agent(
        self,
        existing_agent_id: str,
        user_id: str,
        credentials: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Reuses an existing agent with new user's credentials.
        
        Steps:
        1. Verify agent exists and is active
        2. Store user's credentials (linked to user_id)
        3. Create user-agent mapping
        4. Return agent info
        
        Returns:
            {
                "agent_id": existing_agent_id,
                "reused": true,
                "user_credentials_stored": true,
                "message": "Agent reused with your credentials"
            }
        """
        # Store credentials with user_id
        await credential_manager.store_credentials(
            agent_id=existing_agent_id,
            user_id=user_id,
            credentials=credentials,
        )
        
        # Create user-agent mapping
        await db.execute(
            """
            INSERT INTO user_agent_mappings (user_id, agent_id, is_owner, has_custom_credentials)
            VALUES (:user_id, :agent_id, false, true)
            ON CONFLICT (user_id, agent_id) DO UPDATE
            SET has_custom_credentials = true
            """,
            {
                "user_id": user_id,
                "agent_id": existing_agent_id,
            }
        )
        
        return {
            "agent_id": existing_agent_id,
            "reused": True,
            "user_credentials_stored": True,
        }
    
    async def get_user_agent_credentials(
        self,
        agent_id: str,
        user_id: str,
    ) -> Dict[str, Any]:
        """
        Gets credentials for a specific user's use of an agent.
        
        If user has custom credentials, returns those.
        Otherwise, returns agent's default credentials (if any).
        """
        # Check for user-specific credentials first
        user_creds = await db.fetch_all(
            """
            SELECT credential_type, credential_name, credential_value_encrypted
            FROM agent_credentials
            WHERE agent_id = :agent_id AND user_id = :user_id
            """,
            {"agent_id": agent_id, "user_id": user_id}
        )
        
        if user_creds:
            # Decrypt and return user's credentials
            return await credential_manager.decrypt_credentials(user_creds)
        
        # Fallback to default credentials (if agent has any)
        default_creds = await db.fetch_all(
            """
            SELECT credential_type, credential_name, credential_value_encrypted
            FROM agent_credentials
            WHERE agent_id = :agent_id AND user_id IS NULL
            """,
            {"agent_id": agent_id}
        )
        
        if default_creds:
            return await credential_manager.decrypt_credentials(default_creds)
        
        return {}
```

### 4.6 Agent Loading from Database

```python
# services/agent-factory/src/agent_loader.py

async def load_agent_from_db(agent_id: str) -> DynamicDeepAgent:
    """
    Loads agent configuration from database and recreates Deep Agent instance.
    
    Steps:
    1. Load agent config from dynamic_agents table
    2. Load skills from agent_skills table
    3. Load tools from agent_tools table
    4. Load sub-agents from agent_subagents table
    5. Load credentials (decrypt)
    6. Reconstruct system_prompt (or use stored one)
    7. Create Deep Agent instance
    8. Wrap in DynamicDeepAgent
    """
    # Load agent
    agent_row = await db.fetch_one(
        "SELECT * FROM dynamic_agents WHERE agent_id = :id",
        {"id": agent_id}
    )
    
    # Load skills
    skill_rows = await db.fetch_all(
        "SELECT * FROM agent_skills WHERE agent_id = :id",
        {"id": agent_id}
    )
    skills = [
        Skill(
            name=row["skill_name"],
            description=row["skill_description"],
            confidence_score=row["confidence_score"],
            input_types=json.loads(row["input_types"]),
            output_types=json.loads(row["output_types"]),
        )
        for row in skill_rows
    ]
    
    # Load tools
    tool_rows = await db.fetch_all(
        "SELECT * FROM agent_tools WHERE agent_id = :id",
        {"id": agent_id}
    )
    tools = [row["tool_name"] for row in tool_rows]
    
    # Load sub-agents
    subagent_rows = await db.fetch_all(
        "SELECT subagent_config FROM agent_subagents WHERE agent_id = :id ORDER BY subagent_index",
        {"id": agent_id}
    )
    subagents = [json.loads(row["subagent_config"]) for row in subagent_rows]
    
    # Load credentials
    credentials = await credential_manager.get_credentials(agent_id)
    
    # Use stored system_prompt
    system_prompt = agent_row["system_prompt"]
    
    # Recreate Deep Agent
    # ... (same as creation process)
```

### 4.7 Agent Execution with User Credentials

```python
# When executing an agent, use user-specific credentials

async def execute_agent_with_user_context(
    agent_id: str,
    user_id: str,
    task: str,
) -> AgentResult:
    """
    Executes agent with user's specific credentials.
    
    Steps:
    1. Load agent from database
    2. Get user's credentials for this agent
    3. Inject credentials into tools
    4. Execute agent
    """
    # Load agent
    agent = await load_agent_from_db(agent_id)
    
    # Get user's credentials
    user_credentials = await reuse_manager.get_user_agent_credentials(
        agent_id=agent_id,
        user_id=user_id,
    )
    
    # Inject credentials into tools
    # Tools will use user's credentials when making API calls
    
    # Execute
    return await agent.execute({"task": task})
```

### 4.8 Error Handling & Validation

- Validate tool availability before agent creation
- Validate credential requirements are met before activation
- Handle Deep Agent creation failures gracefully
- Provide clear error messages
- Support agent updates/retries
- Validate system prompt length (max 10,000 characters)

---

## 5. File Structure

```
services/agent-factory/
├── src/
│   ├── __init__.py
│   ├── main.py                    # FastAPI app with workflow endpoints
│   ├── factory.py                  # DeepAgentFactory class
│   ├── dynamic_agent.py            # DynamicDeepAgent wrapper
│   ├── plan_generator.py           # AgentPlanGenerator (LLM-based plan creation)
│   ├── workflow.py                 # AgentCreationWorkflow (state management)
│   ├── agent_matcher.py            # AgentMatcher (find similar agents)
│   ├── agent_reuse.py              # AgentReuseManager (reuse logic)
│   ├── tool_manager.py             # ToolManager (tool discovery & validation)
│   ├── credentials.py             # CredentialManager (collection & encryption)
│   ├── subagent_manager.py         # SubAgentManager (sub-agent config)
│   ├── agent_loader.py             # Load agents from database
│   ├── storage.py                  # Database storage operations
│   ├── database.py                 # Database models & connection
│   └── models.py                   # Pydantic models (requests/responses)
├── requirements.txt                # Add: deepagents, sqlalchemy, etc.
└── Dockerfile
```

---

## 6. Dependencies

### New Dependencies Required

```txt
deepagents>=0.1.0          # Already in agents service
sqlalchemy>=2.0.0          # For database persistence
asyncpg>=0.29.0            # PostgreSQL async driver
pydantic>=2.0.0            # Already available
httpx>=0.27.0              # Already available
```

### Existing Dependencies (Reuse)

- `packages/agent-framework` - BaseAgent, Identity Cards
- `services/mcp-gateway` - Tool discovery
- `services/agents/src/middleware` - Guardrails, Compliance
- `services/agents/src/llm_factory` - LLM configuration

---

## 7. Testing Strategy

### Unit Tests
- Agent config generation
- Deep Agent creation
- Tool validation
- System prompt generation

### Integration Tests
- End-to-end agent creation workflow
- Agent execution
- Registry integration
- Database persistence

### Example Test Cases

```python
async def test_create_agent_from_prompt():
    """Test creating agent from natural language."""
    prompt = "Create an agent that helps me manage my emails"
    agent = await factory.create_from_prompt(prompt)
    assert agent.name == "Email Manager"
    assert "gmail" in agent.tools

async def test_agent_execution():
    """Test executing a task with dynamic agent."""
    result = await agent.execute({"task": "List my recent emails"})
    assert result.success
    assert "emails" in result.data
```

---

## 8. Security Considerations

1. **Trust Level Enforcement**
   - Agents can only use tools matching their trust level
   - Validate tool access before execution

2. **Input Validation**
   - Validate all user inputs
   - Sanitize agent names, descriptions
   - Limit system prompt length

3. **Resource Limits**
   - Set execution timeouts
   - Limit concurrent agent executions
   - Monitor memory usage

4. **Access Control**
   - Track `created_by` for each agent
   - Support agent ownership/permissions
   - Audit agent creation and usage

5. **Credential Security**
   - All credentials encrypted at rest
   - Use strong encryption (AES-256)
   - Credentials never logged or exposed in API responses
   - Support credential rotation
   - OAuth tokens stored via Nango (not in our DB)

---

## 9. Performance Considerations

1. **Lazy Agent Loading**
   - Don't create Deep Agent instances until first use
   - Cache agent instances in memory
   - Support agent pooling for high-traffic agents

2. **Database Optimization**
   - Index agent_id, created_by, status
   - Use connection pooling
   - Implement pagination for agent lists

3. **Tool Discovery Caching**
   - Cache available tools list
   - Refresh periodically (every 5 minutes)

---

## 10. Future Enhancements

### Phase 4 (Future)
- **Agent Templates Library** - Pre-built agent templates
- **Agent Marketplace** - Share agents between users
- **Agent Versioning** - Track agent config changes
- **Agent Analytics** - Usage metrics, performance tracking
- **Multi-Agent Workflows** - Chain multiple agents together
- **Agent Learning** - Agents improve from feedback

---

## 11. Success Metrics

- ✅ Users can create agents from natural language prompts
- ✅ Created agents are immediately available for use
- ✅ Agents integrate with existing MCP tools
- ✅ Agent configs persist across restarts
- ✅ Agents appear in agent registry for discovery
- ✅ Agent execution follows BaseAgent patterns
- ✅ Existing agents are reused when possible (avoiding duplicates)
- ✅ User credentials are isolated per user (same agent, different creds)
- ✅ Agent reuse reduces storage and improves efficiency

---

## 12. Implementation Timeline

### Week 1: Foundation
- [ ] Create DynamicDeepAgent wrapper class
- [ ] Implement DeepAgentFactory core
- [ ] Set up database schema
- [ ] Create database models

### Week 2: Workflow & Integration
- [ ] Implement AgentConfigGenerator (LLM-based)
- [ ] Build AgentCreationWorkflow
- [ ] Integrate with Agent Registry
- [ ] Add tool discovery & validation

### Week 3: API & Persistence
- [ ] Enhance FastAPI endpoints
- [ ] Implement database persistence
- [ ] Add agent lifecycle management
- [ ] Error handling & validation

### Week 4: Testing & Documentation
- [ ] Write unit tests
- [ ] Integration testing
- [ ] API documentation
- [ ] User guide

---

## 13. Risk Assessment

### Low Risk ✅
- Deep Agents framework is already proven (used in ResearchAgent)
- BaseAgent framework is stable
- Database schema is straightforward

### Medium Risk ⚠️
- LLM-based config generation may need tuning
- Tool discovery from MCP Gateway needs error handling
- Agent instance management (memory, cleanup)

### Mitigation Strategies
- Start with template-based agent creation (lower LLM dependency)
- Implement comprehensive error handling
- Add monitoring and logging
- Support manual agent config as fallback

---

## 14. Credential Collection Workflow Example

### Example: Creating an Email Sending Agent

**Step 1: User Request**
```
User: "Create an agent that can send emails"
```

**Step 2: Config Generation**
```json
{
  "name": "Email Sender Agent",
  "description": "Agent that can send emails",
  "tools": ["send_email"],
  "requires_credentials": true
}
```

**Step 3: Credential Requirements Identified**
```json
{
  "requirements": [
    {
      "type": "smtp",
      "name": "smtp_host",
      "label": "SMTP Server Host",
      "description": "Your email server (e.g., smtp.gmail.com)",
      "required": true,
      "input_type": "text"
    },
    {
      "type": "smtp",
      "name": "smtp_port",
      "label": "SMTP Port",
      "description": "SMTP port (usually 587 for TLS)",
      "required": true,
      "input_type": "text"
    },
    {
      "type": "smtp",
      "name": "smtp_username",
      "label": "Email Address",
      "description": "Your email address",
      "required": true,
      "input_type": "email"
    },
    {
      "type": "smtp",
      "name": "smtp_password",
      "label": "Email Password",
      "description": "Your email password or app password",
      "required": true,
      "input_type": "password",
      "sensitive": true
    }
  ]
}
```

**Step 4: User Provides Credentials**
```json
POST /api/agents/{agent_id}/credentials/collect
{
  "smtp": {
    "smtp_host": "smtp.gmail.com",
    "smtp_port": "587",
    "smtp_username": "user@example.com",
    "smtp_password": "app_password_here"
  }
}
```

**Step 5: Credentials Stored (Encrypted)**
- Credentials encrypted using AES-256
- Stored in `agent_credentials` table
- Agent status changed from `pending_credentials` to `active`

**Step 6: Agent Activated**
- Deep Agent instance created
- Credentials injected into tool functions
- Agent ready for use

### Alternative: OAuth-Based Tools

If user requests Gmail sending:
```json
{
  "requirements": [
    {
      "type": "oauth",
      "provider": "gmail",
      "name": "nango_connection",
      "label": "Gmail Connection",
      "description": "Connect your Gmail account",
      "oauth": true
    }
  ],
  "oauth_providers_needed": ["gmail"],
  "has_oauth_connections": {
    "gmail": false  // User needs to connect
  }
}
```

User connects Gmail via existing Integrations panel → Agent automatically uses Nango OAuth token.

---

## 15. Complete User Story Example

### Example: Creating an RFP Drafting Agent

**Step 1: User Request & Similar Agent Check**
```http
POST /api/workflows/create
{
  "prompt": "Create an agent for RFP drafting"
}
```

**Response (No Similar Agent Found):**
```json
{
  "workflow_id": "wf-12345",
  "state": "plan_generated",
  "plan": {
    "name": "RFP Drafting Agent",
    "description": "An intelligent agent that helps draft comprehensive Request for Proposals (RFPs) by researching requirements, gathering information from various sources, and creating well-structured RFP documents.",
    "tools": [
      {
        "name": "search_documents",
        "description": "Searches through existing RFP templates and documents in the knowledge base",
        "type": "custom",
        "justification": "Needed to find similar RFPs for reference and best practices"
      },
      {
        "name": "get_gmail_messages",
        "description": "Accesses Gmail to find RFP requirements and stakeholder communications",
        "type": "mcp",
        "server": "gmail",
        "justification": "User may receive RFP requirements via email"
      },
      {
        "name": "query_knowledge_base",
        "description": "Queries the knowledge base for relevant information",
        "type": "custom",
        "justification": "Access to stored RFP templates and examples"
      },
      {
        "name": "write_file",
        "description": "Writes RFP documents",
        "type": "filesystem",
        "justification": "Create the final RFP document"
      }
    ],
    "sub_agents": [
      {
        "name": "research-assistant",
        "description": "Researches RFP requirements and gathers information from multiple sources",
        "system_prompt": "You are a research specialist focused on gathering comprehensive information for RFP creation. Your role is to search through documents, emails, and knowledge bases to find all relevant requirements, specifications, and context needed for drafting an RFP.",
        "tools": ["search_documents", "query_knowledge_base", "get_gmail_messages"],
        "justification": "Specialized agent for information gathering ensures thorough research"
      },
      {
        "name": "draft-writer",
        "description": "Writes and structures RFP drafts based on gathered information",
        "system_prompt": "You are a technical writer specializing in RFP creation. Your role is to take researched information and create well-structured, comprehensive RFP documents that clearly communicate requirements and evaluation criteria.",
        "tools": ["write_file", "edit_file", "read_file"],
        "justification": "Specialized agent for document creation ensures high-quality output"
      }
    ],
    "capabilities": ["read", "write", "analyze", "communicate"],
    "trust_level": "verified",
    "estimated_credentials": [
      {
        "type": "api_key",
        "name": "openai_api_key",
        "label": "OpenAI API Key",
        "description": "Required for advanced AI writing and analysis capabilities",
        "required": true,
        "input_type": "password"
      }
    ]
  },
  "existing_agent": null  // No similar agent found, will create new one
}
```

**Alternative Response (Similar Agent Found During Plan Generation):**
```json
{
  "workflow_id": "wf-12345",
  "state": "plan_generated",
  "plan": {
    // ... same plan structure
  },
  "existing_agent": {
    "agent_id": "agent-12345",
    "name": "RFP Drafting Agent",
    "created_by": "user-456",
    "created_at": "2024-01-10T08:00:00Z",
    "tools_match": true,
    "sub_agents_match": true,
    "match_score": 100,
    "can_reuse": true,
    "needs_user_credentials": true,
    "message": "A similar agent already exists with the same tools and structure. You can reuse it with your own credentials instead of creating a duplicate. This will save time and storage."
  },
  "suggestion": "reuse"  // System suggests reusing instead of creating
}
```

**Note:** Even if similar agent is found during plan generation, user can still:
- Modify the plan (which may change tools/sub-agents, making it no longer match)
- Choose to create new agent anyway (if they want their own instance)
- Approve and reuse (recommended if match is good)

**Step 2: User Reviews Plan**
```http
GET /api/workflows/wf-12345/plan
```
User sees the plan in UI and decides to make changes.

**Step 3: User Modifies Plan**
```http
POST /api/workflows/wf-12345/modify
{
  "add_tools": ["get_github_repos"],
  "modify_sub_agents": [
    {
      "name": "research-assistant",
      "changes": {
        "add_tools": ["get_github_repos"],
        "description": "Also searches GitHub repositories for technical requirements"
      }
    }
  ]
}
```

**Response:**
```json
{
  "workflow_id": "wf-12345",
  "state": "plan_generated",
  "plan": {
    // Updated plan with modifications
  }
}
```

**Step 4: User Approves Plan**
```http
POST /api/workflows/wf-12345/approve
```

**Response:**
```json
{
  "workflow_id": "wf-12345",
  "state": "plan_approved",
  "credential_requirements": [
    {
      "type": "api_key",
      "name": "openai_api_key",
      "label": "OpenAI API Key",
      "description": "Required for advanced AI writing and analysis capabilities",
      "required": true,
      "input_type": "password"
    }
  ],
  "oauth_providers_needed": ["gmail"],
  "has_existing_oauth": {
    "gmail": true  // User already connected Gmail
  }
}
```

**Step 5: User Provides Credentials**
```http
POST /api/workflows/wf-12345/credentials
{
  "api_key": {
    "openai_api_key": "sk-proj-..."
  }
}
```

**Response:**
```json
{
  "workflow_id": "wf-12345",
  "state": "credentials_collected",
  "missing_requirements": [],
  "ready_to_create": true
}
```

**Step 6: Create Agent (or Reuse Existing)**

Before creating, system checks for similar agents:
- Compares tools (set equality)
- Compares sub-agents structure
- Compares capabilities and trust level
- If match_score >= 90, offers to reuse

```http
POST /api/workflows/wf-12345/create-agent
```

**Scenario A: New Agent Created (No Similar Agent Found)**
```json
{
  "agent_id": "agent-67890",
  "workflow_id": "wf-12345",
  "state": "active",
  "status": "created",
  "reused_existing": false,
  "agent": {
    "name": "RFP Drafting Agent",
    "description": "...",
    "tools_count": 5,
    "sub_agents_count": 2,
    "created_at": "2024-01-15T10:30:00Z"
  },
  "message": "Agent created successfully"
}
```

**Scenario B: Existing Agent Reused (Similar Agent Found)**

System found an existing agent with:
- Same tools: ✅
- Same sub-agents: ✅
- Same capabilities: ✅
- Match score: 100

Instead of creating duplicate, system:
1. Stores user's credentials (linked to user_id)
2. Creates user-agent mapping
3. Returns existing agent_id

```json
{
  "agent_id": "agent-12345",  // Existing agent ID (reused)
  "workflow_id": "wf-12345",
  "state": "active",
  "status": "reused",
  "reused_existing": true,
  "original_agent_id": "agent-12345",
  "agent": {
    "name": "RFP Drafting Agent",
    "description": "...",
    "tools_count": 5,
    "sub_agents_count": 2,
    "created_at": "2024-01-10T08:00:00Z",  // Original creation date
    "created_by": "user-456"  // Original creator
  },
  "message": "Reusing existing agent 'RFP Drafting Agent' with your credentials. The agent was originally created by another user but uses the same tools and structure. Your credentials have been stored securely and will be used when you execute this agent."
}
```

**Benefits of Reuse:**
- ✅ No duplicate agent creation
- ✅ Reduced storage overhead
- ✅ Faster setup (no need to create tools/sub-agents)
- ✅ User's credentials isolated (each user has their own)
- ✅ Agent improvements benefit all users

**Step 7: Agent Available in UI**
```http
GET /api/agents
```

**Response:**
```json
{
  "agents": [
    {
      "agent_id": "agent-67890",
      "name": "RFP Drafting Agent",
      "description": "...",
      "status": "active",
      "created_at": "2024-01-15T10:30:00Z",
      "execution_count": 0
    }
  ]
}
```

**Step 8: User Uses Agent**
```http
POST /api/agents/agent-67890/execute
{
  "task": "Draft an RFP for cloud migration services with focus on security and compliance"
}
```

---

## 16. Agent Reuse Benefits & Considerations

### Benefits
1. **Storage Efficiency**: Avoid duplicate agent definitions in database
2. **Faster Setup**: No need to recreate tools/sub-agents
3. **Credential Isolation**: Each user's credentials stored separately
4. **Shared Improvements**: Updates to agent benefit all users
5. **Resource Optimization**: Single agent instance serves multiple users

### Considerations
1. **Credential Security**: User credentials must be properly isolated
2. **Access Control**: Verify user has permission to use agent
3. **Matching Algorithm**: Must accurately match tools and sub-agents
4. **User Choice**: Allow user to create new agent even if match exists
5. **Agent Updates**: Changes to shared agent affect all users

### Matching Criteria
- **Tools**: Same set (order doesn't matter)
- **Sub-agents**: Same structure (names, tools)
- **Capabilities**: Same capabilities
- **Trust Level**: Same trust level
- **Match Score Threshold**: 90+ for automatic reuse suggestion

---

## 17. Approval Checklist

Before implementation, confirm:
- [ ] Deep Agents library version compatibility
- [ ] Database migration strategy
- [ ] API endpoint naming conventions
- [ ] Agent naming/ID generation strategy
- [ ] Tool discovery approach (MCP Gateway integration)
- [ ] Memory backend selection (FilesystemBackend vs StateBackend)
- [ ] LLM provider for config generation (OpenRouter, OpenAI, Anthropic)
- [ ] Encryption strategy for credentials (AES-256 key management)
- [ ] Credential collection UI/UX flow
- [ ] OAuth integration with Nango for credential-less tools
- [ ] System prompt storage and length limits
- [ ] Sub-agents configuration format and storage
- [ ] Agent matching algorithm (tools, sub-agents, capabilities)
- [ ] User credential isolation strategy
- [ ] Agent reuse decision logic (when to suggest vs. when to auto-reuse)

---

## Conclusion

This plan provides a comprehensive roadmap for implementing dynamic agent creation using Deep Agents. The approach leverages existing infrastructure while adding the necessary components for on-demand agent creation. The phased approach allows for iterative development and testing.

**Next Steps:**
1. Review and approve this plan
2. Set up development environment
3. Begin Phase 1 implementation
4. Iterate based on feedback

