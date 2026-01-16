-- ============================================
-- Migration: Add agent_id column to chat_messages
-- This migration adds the agent_id column for agent-level message isolation
-- ============================================

-- Add agent_id column if it doesn't exist
DO $$
BEGIN
    -- Check if column exists, if not add it
    IF NOT EXISTS (
        SELECT 1 
        FROM information_schema.columns 
        WHERE table_name = 'chat_messages' 
        AND column_name = 'agent_id'
    ) THEN
        ALTER TABLE chat_messages 
        ADD COLUMN agent_id VARCHAR(255);
        
        RAISE NOTICE 'Added agent_id column to chat_messages table';
    ELSE
        RAISE NOTICE 'agent_id column already exists in chat_messages table';
    END IF;
END $$;

-- Create indexes if they don't exist
CREATE INDEX IF NOT EXISTS idx_chat_messages_agent_id ON chat_messages(agent_id);
CREATE INDEX IF NOT EXISTS idx_chat_messages_session_agent ON chat_messages(session_id, agent_id);
CREATE INDEX IF NOT EXISTS idx_chat_messages_agent_created ON chat_messages(agent_id, created_at DESC);

-- Log success
DO $$
BEGIN
    RAISE NOTICE 'Migration: agent_id column added to chat_messages successfully';
END $$;
