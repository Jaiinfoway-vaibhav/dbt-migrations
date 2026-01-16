-- ============================================
-- Migration: Add user_id column to chat_messages
-- This migration adds the user_id column for user tracking
-- ============================================

-- Add user_id column if it doesn't exist
DO $$
BEGIN
    -- Check if column exists, if not add it
    IF NOT EXISTS (
        SELECT 1 
        FROM information_schema.columns 
        WHERE table_name = 'chat_messages' 
        AND column_name = 'user_id'
    ) THEN
        ALTER TABLE chat_messages 
        ADD COLUMN user_id VARCHAR(255);
        
        -- Update existing rows with a default user_id if needed
        -- You may want to set this to a specific value or leave NULL
        -- For now, we'll set it to 'unknown' for existing messages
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

-- Create index if it doesn't exist
CREATE INDEX IF NOT EXISTS idx_chat_messages_user_id ON chat_messages(user_id);

-- Log success
DO $$
BEGIN
    RAISE NOTICE 'Migration: user_id column added to chat_messages successfully';
END $$;
