-- ============================================
-- Complete Database Schema Fix
-- Creates ALL missing tables required by services
-- ============================================

-- ============================================
-- 1. Agent Factory Tables (already created by previous migration)
-- ============================================
-- agent_skills, agent_tools, generated_tools, agent_tool_usage,
-- agent_workflows, agent_subagents, user_agent_mappings
-- (Skip - already created)

-- ============================================
-- 2. Agent Credentials Table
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
-- 3. Agent Connections Table (Nango integration mappings)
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
-- 4. Agent Files Table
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
-- 5. Entities Table (Daily Briefing)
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
-- 6. Document Embeddings Table (RAG Service)
-- ============================================
CREATE TABLE IF NOT EXISTS document_embeddings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    document_id VARCHAR(255) NOT NULL,
    chunk_id VARCHAR(255) UNIQUE NOT NULL,
    session_id VARCHAR(255),
    content TEXT NOT NULL,
    embedding vector(1536), -- OpenAI ada-002 dimension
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
-- 7. Chat Session Permissions Table (WebSocket Service)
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
-- 8. Fix chat_sessions table (add missing columns)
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
    RAISE NOTICE '✅ All missing database tables created successfully';
    RAISE NOTICE '   - agent_credentials';
    RAISE NOTICE '   - agent_connections';
    RAISE NOTICE '   - agent_files';
    RAISE NOTICE '   - entities';
    RAISE NOTICE '   - document_embeddings';
    RAISE NOTICE '   - chat_session_permissions';
    RAISE NOTICE '   - Fixed chat_sessions columns (is_public, share_token, is_active)';
END $$;
