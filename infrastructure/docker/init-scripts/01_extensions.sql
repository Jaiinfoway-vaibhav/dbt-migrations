-- ============================================
-- PostgreSQL Extensions
-- Enable required extensions for IntelliBooksStudio
-- ============================================

-- Enable UUID generation
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Enable pgvector for embeddings (already included in pgvector/pgvector image)
CREATE EXTENSION IF NOT EXISTS vector;

-- Enable trigram similarity for fuzzy search
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Enable full text search
CREATE EXTENSION IF NOT EXISTS btree_gin;

-- Log success
DO $$
BEGIN
    RAISE NOTICE 'PostgreSQL extensions initialized successfully';
END $$;
