-- ============================================
-- Fix Missing intent_confidence Column
-- ============================================

-- Add intent_confidence column to chat_messages table
ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS intent_confidence FLOAT DEFAULT NULL;

-- Create index for queries filtering by confidence
CREATE INDEX IF NOT EXISTS idx_chat_messages_intent_confidence
ON chat_messages(intent_confidence) WHERE intent_confidence IS NOT NULL;

-- Log success
DO $$
BEGIN
    RAISE NOTICE '✅ Fixed missing column:';
    RAISE NOTICE '   - chat_messages.intent_confidence (FLOAT)';
END $$;
