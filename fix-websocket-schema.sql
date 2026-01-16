-- ============================================
-- Fix WebSocket Service Database Schema
-- Add missing columns to chat_sessions table
-- ============================================

-- Add missing columns to chat_sessions table
ALTER TABLE chat_sessions ADD COLUMN IF NOT EXISTS is_public BOOLEAN DEFAULT false;
ALTER TABLE chat_sessions ADD COLUMN IF NOT EXISTS share_token VARCHAR(255) UNIQUE;
ALTER TABLE chat_sessions ADD COLUMN IF NOT EXISTS is_active BOOLEAN DEFAULT true;

-- Create indexes for new columns
CREATE INDEX IF NOT EXISTS idx_chat_sessions_is_public ON chat_sessions(is_public);
CREATE INDEX IF NOT EXISTS idx_chat_sessions_share_token ON chat_sessions(share_token) WHERE share_token IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_chat_sessions_is_active ON chat_sessions(is_active);

-- Log success
DO $$
BEGIN
    RAISE NOTICE '✅ WebSocket service database schema updated successfully';
END $$;
