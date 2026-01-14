-- ============================================
-- Complete Agent Factory Database Schema Fix
-- Creates all missing tables and fixes existing schema
-- ============================================

-- ============================================
-- 1. Fix dynamic_agents table
-- ============================================

-- Add created_by column (rename user_id to created_by for consistency)
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'dynamic_agents' AND column_name = 'user_id'
    ) THEN
        ALTER TABLE dynamic_agents RENAME COLUMN user_id TO created_by;
        RAISE NOTICE 'Renamed user_id to created_by in dynamic_agents';
    END IF;
END $$;

-- Add missing columns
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

-- Update indexes
DROP INDEX IF EXISTS idx_agents_user_id;
CREATE INDEX IF NOT EXISTS idx_agents_created_by ON dynamic_agents(created_by);
CREATE INDEX IF NOT EXISTS idx_agents_workflow_id ON dynamic_agents(workflow_id) WHERE workflow_id IS NOT NULL;

-- ============================================
-- 2. Create agent_skills table
-- ============================================
CREATE TABLE IF NOT EXISTS agent_skills (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    agent_id VARCHAR(255) NOT NULL REFERENCES dynamic_agents(agent_id) ON DELETE CASCADE,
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
-- 3. Create agent_tools table
-- ============================================
CREATE TABLE IF NOT EXISTS agent_tools (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    agent_id VARCHAR(255) NOT NULL REFERENCES dynamic_agents(agent_id) ON DELETE CASCADE,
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
-- 4. Create generated_tools table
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
-- 5. Create agent_tool_usage table (links agents to generated tools)
-- ============================================
CREATE TABLE IF NOT EXISTS agent_tool_usage (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    agent_id VARCHAR(255) NOT NULL REFERENCES dynamic_agents(agent_id) ON DELETE CASCADE,
    tool_id VARCHAR(255) NOT NULL REFERENCES generated_tools(tool_id) ON DELETE CASCADE,
    tool_name VARCHAR(255) NOT NULL,
    is_forked BOOLEAN DEFAULT false,
    user_fork_id VARCHAR(255),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(agent_id, tool_id)
);

CREATE INDEX IF NOT EXISTS idx_agent_tool_usage_agent_id ON agent_tool_usage(agent_id);
CREATE INDEX IF NOT EXISTS idx_agent_tool_usage_tool_id ON agent_tool_usage(tool_id);

-- ============================================
-- 6. Create agent_workflows table
-- ============================================
CREATE TABLE IF NOT EXISTS agent_workflows (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    workflow_id VARCHAR(255) UNIQUE NOT NULL,
    user_id VARCHAR(255) NOT NULL,
    state VARCHAR(100) NOT NULL, -- 'planning', 'generating', 'completed', 'failed'
    original_prompt TEXT NOT NULL,
    plan_json JSONB,
    agent_id VARCHAR(255) REFERENCES dynamic_agents(agent_id) ON DELETE SET NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_agent_workflows_user_id ON agent_workflows(user_id);
CREATE INDEX IF NOT EXISTS idx_agent_workflows_state ON agent_workflows(state);
CREATE INDEX IF NOT EXISTS idx_agent_workflows_agent_id ON agent_workflows(agent_id) WHERE agent_id IS NOT NULL;

-- ============================================
-- 7. Create agent_subagents table
-- ============================================
CREATE TABLE IF NOT EXISTS agent_subagents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    agent_id VARCHAR(255) NOT NULL REFERENCES dynamic_agents(agent_id) ON DELETE CASCADE,
    subagent_id VARCHAR(255) NOT NULL REFERENCES dynamic_agents(agent_id) ON DELETE CASCADE,
    subagent_name VARCHAR(255) NOT NULL,
    subagent_role VARCHAR(255),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(agent_id, subagent_id)
);

CREATE INDEX IF NOT EXISTS idx_agent_subagents_agent_id ON agent_subagents(agent_id);
CREATE INDEX IF NOT EXISTS idx_agent_subagents_subagent_id ON agent_subagents(subagent_id);

-- ============================================
-- 8. Create user_agent_mappings table (for agent reuse)
-- ============================================
CREATE TABLE IF NOT EXISTS user_agent_mappings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id VARCHAR(255) NOT NULL,
    agent_id VARCHAR(255) NOT NULL REFERENCES dynamic_agents(agent_id) ON DELETE CASCADE,
    is_owner BOOLEAN DEFAULT false,
    has_custom_credentials BOOLEAN DEFAULT false,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(user_id, agent_id)
);

CREATE INDEX IF NOT EXISTS idx_user_agent_mappings_user_id ON user_agent_mappings(user_id);
CREATE INDEX IF NOT EXISTS idx_user_agent_mappings_agent_id ON user_agent_mappings(agent_id);

-- Log success
DO $$
BEGIN
    RAISE NOTICE '✅ Agent Factory database schema created/updated successfully';
END $$;
