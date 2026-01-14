-- ============================================
-- Fix Missing Columns in Multiple Tables
-- ============================================

-- 1. Fix documents table (add file_type and total_chars)
ALTER TABLE documents ADD COLUMN IF NOT EXISTS file_type VARCHAR(50) DEFAULT 'document';
ALTER TABLE documents ADD COLUMN IF NOT EXISTS total_chars INTEGER DEFAULT 0;

-- 2. Fix chat_messages table (add sources column)
ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS sources JSONB DEFAULT '[]';

-- 3. Create index for sources column
CREATE INDEX IF NOT EXISTS idx_chat_messages_sources ON chat_messages USING gin(sources);

-- Log success
DO $$
BEGIN
    RAISE NOTICE '✅ Fixed missing columns:';
    RAISE NOTICE '   - documents.file_type';
    RAISE NOTICE '   - documents.total_chars';
    RAISE NOTICE '   - chat_messages.sources';
END $$;
