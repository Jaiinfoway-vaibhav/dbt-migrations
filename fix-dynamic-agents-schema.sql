-- ============================================
-- Fix dynamic_agents table schema
-- Add missing columns required by Agent Factory service
-- ============================================

-- Add created_by column (rename user_id to created_by for consistency)
ALTER TABLE dynamic_agents RENAME COLUMN user_id TO created_by;

-- Add missing columns from Agent Factory storage.py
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

-- Update the index to use created_by instead of user_id
DROP INDEX IF EXISTS idx_agents_user_id;
CREATE INDEX IF NOT EXISTS idx_agents_created_by ON dynamic_agents(created_by);

-- Add index for workflow_id
CREATE INDEX IF NOT EXISTS idx_agents_workflow_id ON dynamic_agents(workflow_id) WHERE workflow_id IS NOT NULL;

-- Log success
DO $$
BEGIN
    RAISE NOTICE 'dynamic_agents table schema updated successfully';
END $$;
