-- ============================================
-- Fix Missing Columns in Multiple Tables
-- ============================================

-- 1. Fix documents table (add file_type and total_chars)
ALTER TABLE documents ADD COLUMN IF NOT EXISTS file_type VARCHAR(50) DEFAULT 'document';
ALTER TABLE documents ADD COLUMN IF NOT EXISTS total_chars INTEGER DEFAULT 0;

-- 2. Fix chat_messages table (add sources and intent columns)
ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS sources JSONB DEFAULT '[]';
ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS intent VARCHAR(100);

-- 3. Fix documents table (add file_extension and processed_at)
ALTER TABLE documents ADD COLUMN IF NOT EXISTS file_extension VARCHAR(20);
ALTER TABLE documents ADD COLUMN IF NOT EXISTS processed_at TIMESTAMP WITH TIME ZONE;

-- 4. Create indexes
CREATE INDEX IF NOT EXISTS idx_chat_messages_sources ON chat_messages USING gin(sources);
CREATE INDEX IF NOT EXISTS idx_chat_messages_intent ON chat_messages(intent) WHERE intent IS NOT NULL;

-- Log success
DO $$
BEGIN
    RAISE NOTICE '✅ Fixed missing columns:';
    RAISE NOTICE '   - documents.file_type';
    RAISE NOTICE '   - documents.total_chars';
    RAISE NOTICE '   - documents.file_extension';
    RAISE NOTICE '   - documents.processed_at';
    RAISE NOTICE '   - chat_messages.sources';
    RAISE NOTICE '   - chat_messages.intent';
END $$;
