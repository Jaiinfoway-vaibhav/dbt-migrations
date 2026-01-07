-- Agent Factory Database Schema
-- This schema supports dynamic agent creation with workflow management and agent reuse

-- Agent Creation Workflows
CREATE TABLE IF NOT EXISTS agent_workflows (
    workflow_id VARCHAR(255) PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    state VARCHAR(50) NOT NULL,  -- initial_request, plan_generated, plan_approved, etc.
    original_prompt TEXT NOT NULL,
    plan_json JSONB,  -- Current plan (may be modified)
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    agent_id VARCHAR(255)  -- Set when agent created
);

CREATE INDEX IF NOT EXISTS idx_agent_workflows_user_id ON agent_workflows(user_id);
CREATE INDEX IF NOT EXISTS idx_agent_workflows_state ON agent_workflows(state);
CREATE INDEX IF NOT EXISTS idx_agent_workflows_agent_id ON agent_workflows(agent_id);

-- Main agents table with all configuration
CREATE TABLE IF NOT EXISTS dynamic_agents (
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
    full_config_json JSONB,  -- Complete agent config as backup
    
    -- Workflow reference
    workflow_id VARCHAR(255) REFERENCES agent_workflows(workflow_id)
);

-- Agent skills with full details
CREATE TABLE IF NOT EXISTS agent_skills (
    agent_id VARCHAR(255) REFERENCES dynamic_agents(agent_id) ON DELETE CASCADE,
    skill_name VARCHAR(255) NOT NULL,
    skill_description TEXT,
    confidence_score FLOAT DEFAULT 0.8 CHECK (confidence_score >= 0.0 AND confidence_score <= 1.0),
    input_types JSONB DEFAULT '[]',  -- ["text/plain", "application/json", etc.]
    output_types JSONB DEFAULT '[]',
    PRIMARY KEY (agent_id, skill_name)
);

-- Agent tools (MCP tools, custom tools)
CREATE TABLE IF NOT EXISTS agent_tools (
    agent_id VARCHAR(255) REFERENCES dynamic_agents(agent_id) ON DELETE CASCADE,
    tool_name VARCHAR(255) NOT NULL,
    tool_type VARCHAR(50) NOT NULL,  -- mcp, custom, filesystem
    tool_server VARCHAR(255),  -- For MCP tools: which server (gmail, github, etc.)
    tool_description TEXT,
    requires_credentials BOOLEAN DEFAULT false,
    PRIMARY KEY (agent_id, tool_name)
);

-- Sub-agents configuration (stored as JSONB for flexibility)
CREATE TABLE IF NOT EXISTS agent_subagents (
    agent_id VARCHAR(255) REFERENCES dynamic_agents(agent_id) ON DELETE CASCADE,
    subagent_index INTEGER NOT NULL,  -- Order of sub-agent
    subagent_config JSONB NOT NULL,  -- {name, description, system_prompt, tools: []}
    PRIMARY KEY (agent_id, subagent_index)
);

-- Agent credentials (encrypted storage)
-- Supports multi-user: same agent can have different credentials per user
CREATE TABLE IF NOT EXISTS agent_credentials (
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
CREATE TABLE IF NOT EXISTS user_agent_mappings (
    user_id VARCHAR(255) NOT NULL,
    agent_id VARCHAR(255) REFERENCES dynamic_agents(agent_id) ON DELETE CASCADE,
    is_owner BOOLEAN DEFAULT false,  -- true if user created the agent
    has_custom_credentials BOOLEAN DEFAULT false,  -- true if user provided their own creds
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, agent_id)
);

-- Agent credential requirements (what credentials are needed)
CREATE TABLE IF NOT EXISTS agent_credential_requirements (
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
CREATE INDEX IF NOT EXISTS idx_dynamic_agents_created_by ON dynamic_agents(created_by);
CREATE INDEX IF NOT EXISTS idx_dynamic_agents_status ON dynamic_agents(status);
CREATE INDEX IF NOT EXISTS idx_dynamic_agents_last_used ON dynamic_agents(last_used_at);
CREATE INDEX IF NOT EXISTS idx_agent_tools_agent_id ON agent_tools(agent_id);
CREATE INDEX IF NOT EXISTS idx_agent_credentials_agent_id ON agent_credentials(agent_id);
CREATE INDEX IF NOT EXISTS idx_agent_credentials_user_id ON agent_credentials(user_id);
CREATE INDEX IF NOT EXISTS idx_user_agent_mappings_user_id ON user_agent_mappings(user_id);
CREATE INDEX IF NOT EXISTS idx_user_agent_mappings_agent_id ON user_agent_mappings(agent_id);

-- Generated Tools Registry
CREATE TABLE IF NOT EXISTS generated_tools (
    tool_id VARCHAR(255) PRIMARY KEY,
    tool_name VARCHAR(255) NOT NULL,
    tool_code TEXT NOT NULL,
    tool_description TEXT,
    dependencies JSONB, -- ["textblob", "pytesseract"]
    created_by VARCHAR(255) NOT NULL, -- user_id
    is_shared BOOLEAN DEFAULT false, -- Can other users use this?
    is_system_tool BOOLEAN DEFAULT false, -- System-wide available tool
    parent_tool_id VARCHAR(255) REFERENCES generated_tools(tool_id), -- For forked tools
    version INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(50) DEFAULT 'active', -- active, deprecated, deleted
    UNIQUE(created_by, tool_name, version)
);

CREATE INDEX IF NOT EXISTS idx_tools_name ON generated_tools(tool_name);
CREATE INDEX IF NOT EXISTS idx_tools_shared ON generated_tools(is_shared, status);
CREATE INDEX IF NOT EXISTS idx_tools_created_by ON generated_tools(created_by);
CREATE INDEX IF NOT EXISTS idx_tools_parent ON generated_tools(parent_tool_id);

-- Tool Usage Tracking (which agents use which tools)
CREATE TABLE IF NOT EXISTS agent_tool_usage (
    agent_id VARCHAR(255) REFERENCES dynamic_agents(agent_id) ON DELETE CASCADE,
    tool_id VARCHAR(255) REFERENCES generated_tools(tool_id) ON DELETE CASCADE,
    tool_name VARCHAR(255) NOT NULL, -- Denormalized for quick lookup
    is_forked BOOLEAN DEFAULT false, -- Did user fork this tool?
    user_fork_id VARCHAR(255) REFERENCES generated_tools(tool_id), -- User's fork if exists
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (agent_id, tool_id)
);

CREATE INDEX IF NOT EXISTS idx_agent_tool_usage_agent ON agent_tool_usage(agent_id);
CREATE INDEX IF NOT EXISTS idx_agent_tool_usage_tool ON agent_tool_usage(tool_id);

-- Agent-Connection Mappings (for MCP OAuth isolation)
-- Maps agents to specific Nango connections, allowing multiple agents to use different connections
-- for the same MCP server (e.g., Agent1 uses Gmail account A, Agent2 uses Gmail account B)
CREATE TABLE IF NOT EXISTS agent_connections (
    agent_id VARCHAR(255) REFERENCES dynamic_agents(agent_id) ON DELETE CASCADE,
    user_id VARCHAR(255) NOT NULL,
    mcp_server_name VARCHAR(255) NOT NULL,  -- e.g., 'gmail-mcp', 'slack-mcp'
    nango_provider_key VARCHAR(255) NOT NULL,  -- e.g., 'google-mail', 'slack'
    nango_connection_id VARCHAR(255) NOT NULL,  -- The specific Nango connection ID to use
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (agent_id, user_id, mcp_server_name)
);

CREATE INDEX IF NOT EXISTS idx_agent_connections_agent_id ON agent_connections(agent_id);
CREATE INDEX IF NOT EXISTS idx_agent_connections_user_id ON agent_connections(user_id);
CREATE INDEX IF NOT EXISTS idx_agent_connections_mcp_server ON agent_connections(mcp_server_name);

-- Agent Files (for file uploads during chat)
CREATE TABLE IF NOT EXISTS agent_files (
    file_id VARCHAR(255) PRIMARY KEY,
    agent_id VARCHAR(255) REFERENCES dynamic_agents(agent_id) ON DELETE CASCADE,
    user_id VARCHAR(255) NOT NULL,
    session_id VARCHAR(255),  -- Optional: associate with chat session
    filename VARCHAR(255) NOT NULL,
    file_type VARCHAR(50) NOT NULL,  -- pdf, docx, txt, jpg, png, etc.
    file_path TEXT NOT NULL,  -- Storage path
    extracted_text TEXT,  -- Extracted text content
    file_size INTEGER,  -- Size in bytes
    mime_type VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    metadata JSONB DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_agent_files_agent_id ON agent_files(agent_id);
CREATE INDEX IF NOT EXISTS idx_agent_files_user_id ON agent_files(user_id);
CREATE INDEX IF NOT EXISTS idx_agent_files_session_id ON agent_files(session_id);

-- Function to find similar agents (for reuse detection)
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

