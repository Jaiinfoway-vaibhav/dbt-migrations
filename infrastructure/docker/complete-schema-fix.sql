-- Complete database schema fix
-- Run with: docker exec -i intellibooks-postgres psql -U admin -d intellibooks < complete-schema-fix.sql

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Fix dynamic_agents table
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
ALTER TABLE dynamic_agents ADD COLUMN IF NOT EXISTS created_by VARCHAR(255) DEFAULT 'system';
ALTER TABLE dynamic_agents ALTER COLUMN user_id DROP NOT NULL;

-- Fix chat_sessions table
ALTER TABLE chat_sessions ADD COLUMN IF NOT EXISTS is_public BOOLEAN DEFAULT false;
ALTER TABLE chat_sessions ADD COLUMN IF NOT EXISTS share_token VARCHAR(255);
ALTER TABLE chat_sessions ADD COLUMN IF NOT EXISTS is_active BOOLEAN DEFAULT true;

-- Fix user_agent_mappings table
ALTER TABLE user_agent_mappings ADD COLUMN IF NOT EXISTS is_owner BOOLEAN DEFAULT false;
ALTER TABLE user_agent_mappings ADD COLUMN IF NOT EXISTS has_custom_credentials BOOLEAN DEFAULT false;
ALTER TABLE user_agent_mappings ADD COLUMN IF NOT EXISTS permissions JSONB DEFAULT '[]'::jsonb;

-- Create agent_skills table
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

-- Create generated_tools table
CREATE TABLE IF NOT EXISTS generated_tools (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tool_id VARCHAR(255) UNIQUE NOT NULL,
    tool_name VARCHAR(255) NOT NULL,
    tool_description TEXT,
    tool_code TEXT NOT NULL,
    dependencies JSONB DEFAULT '[]',
    created_by VARCHAR(255) NOT NULL,
    is_shared BOOLEAN DEFAULT false,
    status VARCHAR(50) DEFAULT 'active',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create agent_workflows table
CREATE TABLE IF NOT EXISTS agent_workflows (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    workflow_id VARCHAR(255) UNIQUE NOT NULL,
    user_id VARCHAR(255) NOT NULL,
    state VARCHAR(100) NOT NULL,
    original_prompt TEXT NOT NULL,
    plan_json JSONB,
    agent_id VARCHAR(255),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create indexes
CREATE INDEX IF NOT EXISTS idx_agent_skills_agent_id ON agent_skills(agent_id);
CREATE INDEX IF NOT EXISTS idx_generated_tools_created_by ON generated_tools(created_by);
CREATE INDEX IF NOT EXISTS idx_agent_workflows_user_id ON agent_workflows(user_id);
CREATE INDEX IF NOT EXISTS idx_chat_sessions_is_active ON chat_sessions(is_active);
