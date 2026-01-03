-- ============================================
-- Add Sharing Support to chat_sessions
-- Migration to consolidate sharing features to primary PostgreSQL database
-- ============================================

-- Add sharing columns to chat_sessions
ALTER TABLE chat_sessions
ADD COLUMN IF NOT EXISTS is_public BOOLEAN DEFAULT false,
ADD COLUMN IF NOT EXISTS share_token VARCHAR(255) UNIQUE;

-- Create index for share_token for fast lookups
CREATE INDEX IF NOT EXISTS idx_chat_sessions_share_token ON chat_sessions(share_token) WHERE share_token IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_chat_sessions_is_public ON chat_sessions(is_public) WHERE is_public = true;

-- ============================================
-- Chat Session Permissions Table
-- Stores collaborator permissions for shared chat sessions
-- ============================================
CREATE TABLE IF NOT EXISTS chat_session_permissions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    session_id UUID NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
    user_id VARCHAR(255) NOT NULL, -- Clerk User ID of the collaborator
    role VARCHAR(50) NOT NULL,     -- 'viewer', 'editor'
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE (session_id, user_id)
);

CREATE INDEX IF NOT EXISTS idx_chat_session_permissions_session_id ON chat_session_permissions(session_id);
CREATE INDEX IF NOT EXISTS idx_chat_session_permissions_user_id ON chat_session_permissions(user_id);

-- Update trigger for chat_session_permissions
DROP TRIGGER IF EXISTS update_chat_session_permissions_updated_at ON chat_session_permissions;
CREATE TRIGGER update_chat_session_permissions_updated_at
    BEFORE UPDATE ON chat_session_permissions
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

