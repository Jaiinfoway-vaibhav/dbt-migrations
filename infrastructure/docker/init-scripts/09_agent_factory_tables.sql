-- ============================================
-- Agent Factory and Related Services Tables
-- Complete schema for agent management system
-- ============================================

-- ============================================
-- 1. Fix dynamic_agents table (add missing columns)
-- ============================================
ALTER TABLE dynamic_agents ADD COLUMN IF NOT EXISTS trust_level VARCHAR(50) DEFAULT 'low';
ALTER TABLE dynamic_agents ADD COLUMN IF NOT EXISTS llm_provider VARCHAR(100);
ALTER TABLE dynamic_agents ADD COLUMN IF NOT EXISTS llm_model VARCHAR(100);
ALTER TABLE dynamic_agents ADD COLUMN IF NOT EXISTS llm_temperature FLOAT DEFAULT 0.7;
ALTER TABLE dynamic_agents ADD COLUMN IF NOT EXISTS llm_max_tokens INTEGER DEFAULT 4096;
ALTER TABLE dynamic_agents ADD COLUMN IF NOT EXISTS workflow_id VARCHAR(255);
ALTER TABLE dynamic_agents ADD COLUMN IF NOT EXISTS enable_memory BOOLEAN DEFAULT false;
ALTER TABLE dynamic_agents ADD COLUMN IF NOT EXISTS memory_backend_type VARCHAR(100);
ALTER TABLE dynamic_agents ADD COLUMN IF NOT EXISTS metadata JSONB DEFAULT '{}';
ALTER TABLE dynamic_agents ADD COLUMN IF NOT EXISTS execution_count INTEGER DEFAULT 0;
ALTER TABLE dynamic_agents ADD COLUMN IF NOT EXISTS created_by VARCHAR(255);

-- Rename user_id to created_by if it exists
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'dynamic_agents' AND column_name = 'user_id'
        AND NOT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_name = 'dynamic_agents' AND column_name = 'created_by'
        )
    ) THEN
        ALTER TABLE dynamic_agents RENAME COLUMN user_id TO created_by;
    END IF;
END $$;

-- Add indexes
CREATE INDEX IF NOT EXISTS idx_agents_created_by ON dynamic_agents(created_by);
CREATE INDEX IF NOT EXISTS idx_agents_workflow_id ON dynamic_agents(workflow_id) WHERE workflow_id IS NOT NULL;

-- ============================================
-- 2. Agent Skills Table
-- ============================================
CREATE TABLE IF NOT EXISTS agent_skills (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    agent_id VARCHAR(255) NOT NULL,
    skill_name VARCHAR(255) NOT NULL,
    skill_description TEXT,
    confidence_score FLOAT DEFAULT 0.8,
    input_types JSONB DEFAULT '[]',
    output_types JSONB DEFAULT '[]',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(agent_id, skill_name)
);

CREATE INDEX IF NOT EXISTS idx_agent_skills_agent_id ON agent_skills(agent_id);
CREATE INDEX IF NOT EXISTS idx_agent_skills_skill_name ON agent_skills(skill_name);

-- ============================================
-- 3. Agent Tools Table
-- ============================================
CREATE TABLE IF NOT EXISTS agent_tools (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    agent_id VARCHAR(255) NOT NULL,
    tool_name VARCHAR(255) NOT NULL,
    tool_type VARCHAR(100), -- 'mcp', 'custom', 'filesystem', 'generated'
    tool_server VARCHAR(255), -- For MCP tools
    tool_description TEXT,
    requires_credentials BOOLEAN DEFAULT false,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(agent_id, tool_name)
);

CREATE INDEX IF NOT EXISTS idx_agent_tools_agent_id ON agent_tools(agent_id);
CREATE INDEX IF NOT EXISTS idx_agent_tools_tool_type ON agent_tools(tool_type);

-- ============================================
-- 4. Generated Tools Table
-- ============================================
CREATE TABLE IF NOT EXISTS generated_tools (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tool_id VARCHAR(255) UNIQUE NOT NULL,
    tool_name VARCHAR(255) NOT NULL,
    tool_description TEXT,
    tool_code TEXT NOT NULL,
    dependencies JSONB DEFAULT '[]',
    created_by VARCHAR(255) NOT NULL,
    is_shared BOOLEAN DEFAULT false,
    status VARCHAR(50) DEFAULT 'active', -- 'active', 'deleted'
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_generated_tools_created_by ON generated_tools(created_by);
CREATE INDEX IF NOT EXISTS idx_generated_tools_status ON generated_tools(status);
CREATE INDEX IF NOT EXISTS idx_generated_tools_is_shared ON generated_tools(is_shared);

-- ============================================
-- 5. Agent Tool Usage Table (links agents to generated tools)
-- ============================================
CREATE TABLE IF NOT EXISTS agent_tool_usage (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    agent_id VARCHAR(255) NOT NULL,
    tool_id VARCHAR(255) NOT NULL,
    tool_name VARCHAR(255) NOT NULL,
    is_forked BOOLEAN DEFAULT false,
    user_fork_id VARCHAR(255),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(agent_id, tool_id)
);

CREATE INDEX IF NOT EXISTS idx_agent_tool_usage_agent_id ON agent_tool_usage(agent_id);
CREATE INDEX IF NOT EXISTS idx_agent_tool_usage_tool_id ON agent_tool_usage(tool_id);

-- ============================================
-- 6. Agent Workflows Table
-- ============================================
CREATE TABLE IF NOT EXISTS agent_workflows (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    workflow_id VARCHAR(255) UNIQUE NOT NULL,
    user_id VARCHAR(255) NOT NULL,
    state VARCHAR(100) NOT NULL, -- 'planning', 'generating', 'completed', 'failed'
    original_prompt TEXT NOT NULL,
    plan_json JSONB,
    agent_id VARCHAR(255),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_agent_workflows_user_id ON agent_workflows(user_id);
CREATE INDEX IF NOT EXISTS idx_agent_workflows_state ON agent_workflows(state);
CREATE INDEX IF NOT EXISTS idx_agent_workflows_agent_id ON agent_workflows(agent_id) WHERE agent_id IS NOT NULL;

-- ============================================
-- 7. Agent Subagents Table
-- ============================================
CREATE TABLE IF NOT EXISTS agent_subagents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    agent_id VARCHAR(255) NOT NULL,
    subagent_id VARCHAR(255) NOT NULL,
    subagent_name VARCHAR(255) NOT NULL,
    subagent_role VARCHAR(255),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(agent_id, subagent_id)
);

CREATE INDEX IF NOT EXISTS idx_agent_subagents_agent_id ON agent_subagents(agent_id);
CREATE INDEX IF NOT EXISTS idx_agent_subagents_subagent_id ON agent_subagents(subagent_id);

-- ============================================
-- 8. User Agent Mappings Table (for agent reuse)
-- ============================================
CREATE TABLE IF NOT EXISTS user_agent_mappings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id VARCHAR(255) NOT NULL,
    agent_id VARCHAR(255) NOT NULL,
    is_owner BOOLEAN DEFAULT false,
    has_custom_credentials BOOLEAN DEFAULT false,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(user_id, agent_id)
);

CREATE INDEX IF NOT EXISTS idx_user_agent_mappings_user_id ON user_agent_mappings(user_id);
CREATE INDEX IF NOT EXISTS idx_user_agent_mappings_agent_id ON user_agent_mappings(agent_id);

-- ============================================
-- 9. Agent Credentials Table
-- ============================================
CREATE TABLE IF NOT EXISTS agent_credentials (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    agent_id VARCHAR(255) NOT NULL,
    user_id VARCHAR(255) NOT NULL,
    credential_type VARCHAR(100) NOT NULL, -- 'mcp', 'api_key', 'oauth', etc.
    credential_name VARCHAR(255) NOT NULL, -- e.g., 'gmail_access_token'
    credential_value_encrypted TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(agent_id, user_id, credential_type, credential_name)
);

CREATE INDEX IF NOT EXISTS idx_agent_credentials_agent_id ON agent_credentials(agent_id);
CREATE INDEX IF NOT EXISTS idx_agent_credentials_user_id ON agent_credentials(user_id);
CREATE INDEX IF NOT EXISTS idx_agent_credentials_type ON agent_credentials(credential_type);

-- ============================================
-- 10. Agent Connections Table (Nango integration mappings)
-- ============================================
CREATE TABLE IF NOT EXISTS agent_connections (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    agent_id VARCHAR(255) NOT NULL,
    user_id VARCHAR(255) NOT NULL,
    mcp_server_name VARCHAR(255) NOT NULL, -- 'gmail-mcp', 'github-mcp', etc.
    nango_provider_key VARCHAR(255), -- Nango provider config key
    nango_connection_id VARCHAR(255), -- Nango connection ID
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(agent_id, user_id, mcp_server_name)
);

CREATE INDEX IF NOT EXISTS idx_agent_connections_agent_id ON agent_connections(agent_id);
CREATE INDEX IF NOT EXISTS idx_agent_connections_user_id ON agent_connections(user_id);
CREATE INDEX IF NOT EXISTS idx_agent_connections_server ON agent_connections(mcp_server_name);

-- ============================================
-- 11. Agent Files Table
-- ============================================
CREATE TABLE IF NOT EXISTS agent_files (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    agent_id VARCHAR(255) NOT NULL,
    user_id VARCHAR(255) NOT NULL,
    file_id VARCHAR(255) UNIQUE NOT NULL,
    file_name VARCHAR(500) NOT NULL,
    file_path TEXT,
    file_size BIGINT,
    mime_type VARCHAR(100),
    file_type VARCHAR(50), -- 'document', 'image', 'code', etc.
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_agent_files_agent_id ON agent_files(agent_id);
CREATE INDEX IF NOT EXISTS idx_agent_files_user_id ON agent_files(user_id);
CREATE INDEX IF NOT EXISTS idx_agent_files_file_id ON agent_files(file_id);

-- ============================================
-- 12. Entities Table (Daily Briefing)
-- ============================================
CREATE TABLE IF NOT EXISTS entities (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    entity_id VARCHAR(255) UNIQUE NOT NULL,
    entity_type VARCHAR(100) NOT NULL, -- 'person', 'project', 'document', 'topic'
    name VARCHAR(500) NOT NULL,
    display_name VARCHAR(500),
    aliases JSONB DEFAULT '[]',
    attributes JSONB DEFAULT '{}',
    stats JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_entities_entity_id ON entities(entity_id);
CREATE INDEX IF NOT EXISTS idx_entities_type ON entities(entity_type);
CREATE INDEX IF NOT EXISTS idx_entities_name ON entities(name);

-- ============================================
-- 13. Document Embeddings Table (RAG Service)
-- ============================================
CREATE TABLE IF NOT EXISTS document_embeddings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    document_id VARCHAR(255) NOT NULL,
    chunk_id VARCHAR(255) UNIQUE NOT NULL,
    session_id VARCHAR(255),
    content TEXT NOT NULL,
    embedding vector(384), -- all-MiniLM-L6-v2 dimension (used by RAG service)
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_document_embeddings_document_id ON document_embeddings(document_id);
CREATE INDEX IF NOT EXISTS idx_document_embeddings_chunk_id ON document_embeddings(chunk_id);
CREATE INDEX IF NOT EXISTS idx_document_embeddings_session_id ON document_embeddings(session_id);

-- Vector similarity search index (HNSW for better performance)
CREATE INDEX IF NOT EXISTS idx_document_embeddings_hnsw
ON document_embeddings USING hnsw (embedding vector_cosine_ops);

-- ============================================
-- 14. Chat Session Permissions Table (WebSocket Service)
-- ============================================
CREATE TABLE IF NOT EXISTS chat_session_permissions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    session_id VARCHAR(255) NOT NULL,
    user_id VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL, -- 'owner', 'editor', 'viewer'
    granted_by VARCHAR(255),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(session_id, user_id)
);

CREATE INDEX IF NOT EXISTS idx_chat_session_permissions_session ON chat_session_permissions(session_id);
CREATE INDEX IF NOT EXISTS idx_chat_session_permissions_user ON chat_session_permissions(user_id);
CREATE INDEX IF NOT EXISTS idx_chat_session_permissions_role ON chat_session_permissions(role);

-- ============================================
-- 15. Fix chat_sessions table (add missing columns)
-- ============================================
ALTER TABLE chat_sessions ADD COLUMN IF NOT EXISTS is_public BOOLEAN DEFAULT false;
ALTER TABLE chat_sessions ADD COLUMN IF NOT EXISTS share_token VARCHAR(255) UNIQUE;
ALTER TABLE chat_sessions ADD COLUMN IF NOT EXISTS is_active BOOLEAN DEFAULT true;

CREATE INDEX IF NOT EXISTS idx_chat_sessions_is_public ON chat_sessions(is_public);
CREATE INDEX IF NOT EXISTS idx_chat_sessions_share_token ON chat_sessions(share_token) WHERE share_token IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_chat_sessions_is_active ON chat_sessions(is_active);

-- Log success
DO $$
BEGIN
    RAISE NOTICE 'Agent Factory and related services tables initialized successfully';
END $$;
