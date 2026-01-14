-- ============================================
-- Fix document_embeddings table vector dimensions
-- Change from 1536 (OpenAI) to 384 (all-MiniLM-L6-v2)
-- ============================================

-- Drop existing table and recreate with correct dimensions
DROP TABLE IF EXISTS document_embeddings CASCADE;

CREATE TABLE document_embeddings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    document_id VARCHAR(255) NOT NULL,
    chunk_id VARCHAR(255) UNIQUE NOT NULL,
    session_id VARCHAR(255),
    content TEXT NOT NULL,
    embedding vector(384), -- all-MiniLM-L6-v2 dimension (used by RAG service)
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX idx_document_embeddings_document_id ON document_embeddings(document_id);
CREATE INDEX idx_document_embeddings_chunk_id ON document_embeddings(chunk_id);
CREATE INDEX idx_document_embeddings_session_id ON document_embeddings(session_id);

-- Vector similarity search index (HNSW for better performance)
CREATE INDEX idx_document_embeddings_hnsw
ON document_embeddings USING hnsw (embedding vector_cosine_ops);

-- Log success
DO $$
BEGIN
    RAISE NOTICE '✅ Fixed document_embeddings vector dimensions to 384 (all-MiniLM-L6-v2)';
END $$;
