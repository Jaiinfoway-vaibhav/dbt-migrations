-- ============================================
-- Migration: Add all missing columns to chat_sessions and chat_messages
-- This migration ensures all columns from the schema exist in the database
-- ============================================

-- ============================================
-- Chat Sessions Table Migrations
-- ============================================

-- Add last_activity_at column if it doesn't exist
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 
        FROM information_schema.columns 
        WHERE table_name = 'chat_sessions' 
        AND column_name = 'last_activity_at'
    ) THEN
        ALTER TABLE chat_sessions 
        ADD COLUMN last_activity_at TIMESTAMP WITH TIME ZONE DEFAULT NOW();
        
        -- Set default value for existing rows
        UPDATE chat_sessions 
        SET last_activity_at = COALESCE(updated_at, created_at, NOW())
        WHERE last_activity_at IS NULL;
        
        RAISE NOTICE 'Added last_activity_at column to chat_sessions table';
    ELSE
        RAISE NOTICE 'last_activity_at column already exists in chat_sessions table';
    END IF;
END $$;

-- Add context column if it doesn't exist
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 
        FROM information_schema.columns 
        WHERE table_name = 'chat_sessions' 
        AND column_name = 'context'
    ) THEN
        ALTER TABLE chat_sessions 
        ADD COLUMN context JSONB DEFAULT '{}';
        
        RAISE NOTICE 'Added context column to chat_sessions table';
    ELSE
        RAISE NOTICE 'context column already exists in chat_sessions table';
    END IF;
END $$;

-- Add metadata column if it doesn't exist
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 
        FROM information_schema.columns 
        WHERE table_name = 'chat_sessions' 
        AND column_name = 'metadata'
    ) THEN
        ALTER TABLE chat_sessions 
        ADD COLUMN metadata JSONB DEFAULT '{}';
        
        RAISE NOTICE 'Added metadata column to chat_sessions table';
    ELSE
        RAISE NOTICE 'metadata column already exists in chat_sessions table';
    END IF;
END $$;

-- Create indexes for chat_sessions if they don't exist
CREATE INDEX IF NOT EXISTS idx_chat_sessions_last_activity ON chat_sessions(last_activity_at DESC);

-- ============================================
-- Chat Messages Table Migrations
-- ============================================

-- Add agent_id column if it doesn't exist (already done, but keep for completeness)
DO $$
BEGIN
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

-- Add user_id column if it doesn't exist (already done, but keep for completeness)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 
        FROM information_schema.columns 
        WHERE table_name = 'chat_messages' 
        AND column_name = 'user_id'
    ) THEN
        ALTER TABLE chat_messages 
        ADD COLUMN user_id VARCHAR(255);
        
        -- Update existing rows with a default user_id
        UPDATE chat_messages 
        SET user_id = 'unknown' 
        WHERE user_id IS NULL;
        
        -- Make it NOT NULL after setting defaults
        ALTER TABLE chat_messages 
        ALTER COLUMN user_id SET NOT NULL;
        
        RAISE NOTICE 'Added user_id column to chat_messages table';
    ELSE
        RAISE NOTICE 'user_id column already exists in chat_messages table';
    END IF;
END $$;

-- Add tool_calls column if it doesn't exist
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 
        FROM information_schema.columns 
        WHERE table_name = 'chat_messages' 
        AND column_name = 'tool_calls'
    ) THEN
        ALTER TABLE chat_messages 
        ADD COLUMN tool_calls JSONB DEFAULT '[]';
        
        RAISE NOTICE 'Added tool_calls column to chat_messages table';
    ELSE
        RAISE NOTICE 'tool_calls column already exists in chat_messages table';
    END IF;
END $$;

-- Add tool_results column if it doesn't exist
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 
        FROM information_schema.columns 
        WHERE table_name = 'chat_messages' 
        AND column_name = 'tool_results'
    ) THEN
        ALTER TABLE chat_messages 
        ADD COLUMN tool_results JSONB DEFAULT '[]';
        
        RAISE NOTICE 'Added tool_results column to chat_messages table';
    ELSE
        RAISE NOTICE 'tool_results column already exists in chat_messages table';
    END IF;
END $$;

-- Add metadata column if it doesn't exist
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 
        FROM information_schema.columns 
        WHERE table_name = 'chat_messages' 
        AND column_name = 'metadata'
    ) THEN
        ALTER TABLE chat_messages 
        ADD COLUMN metadata JSONB DEFAULT '{}';
        
        RAISE NOTICE 'Added metadata column to chat_messages table';
    ELSE
        RAISE NOTICE 'metadata column already exists in chat_messages table';
    END IF;
END $$;

-- Add intent_confidence column if it doesn't exist
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 
        FROM information_schema.columns 
        WHERE table_name = 'chat_messages' 
        AND column_name = 'intent_confidence'
    ) THEN
        ALTER TABLE chat_messages 
        ADD COLUMN intent_confidence FLOAT DEFAULT NULL;
        
        RAISE NOTICE 'Added intent_confidence column to chat_messages table';
    ELSE
        RAISE NOTICE 'intent_confidence column already exists in chat_messages table';
    END IF;
END $$;

-- Add rag_used column if it doesn't exist
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 
        FROM information_schema.columns 
        WHERE table_name = 'chat_messages' 
        AND column_name = 'rag_used'
    ) THEN
        ALTER TABLE chat_messages 
        ADD COLUMN rag_used BOOLEAN DEFAULT FALSE;
        
        RAISE NOTICE 'Added rag_used column to chat_messages table';
    ELSE
        RAISE NOTICE 'rag_used column already exists in chat_messages table';
    END IF;
END $$;

-- Add processing_time_ms column if it doesn't exist
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 
        FROM information_schema.columns 
        WHERE table_name = 'chat_messages' 
        AND column_name = 'processing_time_ms'
    ) THEN
        ALTER TABLE chat_messages 
        ADD COLUMN processing_time_ms INTEGER DEFAULT NULL;
        
        RAISE NOTICE 'Added processing_time_ms column to chat_messages table';
    ELSE
        RAISE NOTICE 'processing_time_ms column already exists in chat_messages table';
    END IF;
END $$;

-- Create indexes for chat_messages if they don't exist
CREATE INDEX IF NOT EXISTS idx_chat_messages_agent_id ON chat_messages(agent_id);
CREATE INDEX IF NOT EXISTS idx_chat_messages_session_agent ON chat_messages(session_id, agent_id);
CREATE INDEX IF NOT EXISTS idx_chat_messages_agent_created ON chat_messages(agent_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_chat_messages_user_id ON chat_messages(user_id);
CREATE INDEX IF NOT EXISTS idx_chat_messages_intent_confidence ON chat_messages(intent_confidence) WHERE intent_confidence IS NOT NULL;

-- Log success
DO $$
BEGIN
    RAISE NOTICE 'Migration: All missing columns added successfully';
END $$;
