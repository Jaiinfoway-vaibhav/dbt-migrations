-- ============================================
-- Knowledge Graph History Schema
-- Tracks mind map generations and entity extraction history
-- ============================================

-- ============================================
-- Knowledge Graph Snapshots Table
-- Stores historical versions of generated mind maps
-- ============================================
CREATE TABLE IF NOT EXISTS knowledge_graph_snapshots (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    snapshot_id VARCHAR(255) UNIQUE NOT NULL,
    session_id UUID NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
    user_id VARCHAR(255) NOT NULL,

    -- Snapshot metadata
    title VARCHAR(500),
    description TEXT,
    snapshot_type VARCHAR(50) DEFAULT 'auto',  -- 'auto', 'manual', 'document_upload', 'query'

    -- Graph statistics
    nodes_count INTEGER DEFAULT 0,
    edges_count INTEGER DEFAULT 0,
    entities_count INTEGER DEFAULT 0,
    relationships_count INTEGER DEFAULT 0,

    -- Graph data (stored as JSON for history)
    graph_data JSONB NOT NULL,  -- Full graph with nodes and edges

    -- Source tracking
    source_documents TEXT[],  -- Array of document_ids that contributed
    triggered_by VARCHAR(255),  -- What triggered this snapshot: 'upload', 'query', 'manual', 'scheduled'

    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_kg_snapshots_snapshot_id ON knowledge_graph_snapshots(snapshot_id);
CREATE INDEX IF NOT EXISTS idx_kg_snapshots_session_id ON knowledge_graph_snapshots(session_id);
CREATE INDEX IF NOT EXISTS idx_kg_snapshots_user_id ON knowledge_graph_snapshots(user_id);
CREATE INDEX IF NOT EXISTS idx_kg_snapshots_created_at ON knowledge_graph_snapshots(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_kg_snapshots_source_docs ON knowledge_graph_snapshots USING GIN(source_documents);

-- ============================================
-- Entity Extraction History Table
-- Tracks when entities were extracted from documents
-- ============================================
CREATE TABLE IF NOT EXISTS entity_extraction_history (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    extraction_id VARCHAR(255) UNIQUE NOT NULL,
    document_id VARCHAR(255) NOT NULL,
    session_id UUID NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
    user_id VARCHAR(255) NOT NULL,

    -- Extraction results
    entities_extracted INTEGER DEFAULT 0,
    relationships_extracted INTEGER DEFAULT 0,
    extraction_status VARCHAR(50) DEFAULT 'completed',  -- 'pending', 'processing', 'completed', 'failed'
    error_message TEXT,

    -- Processing metrics
    processing_time_ms FLOAT,
    llm_provider VARCHAR(50),
    llm_model VARCHAR(100),

    -- Extracted entities (denormalized for history)
    entities JSONB DEFAULT '[]',  -- Array of extracted entities
    relationships JSONB DEFAULT '[]',  -- Array of extracted relationships

    -- Timestamps
    started_at TIMESTAMP WITH TIME ZONE,
    completed_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_entity_extraction_extraction_id ON entity_extraction_history(extraction_id);
CREATE INDEX IF NOT EXISTS idx_entity_extraction_document_id ON entity_extraction_history(document_id);
CREATE INDEX IF NOT EXISTS idx_entity_extraction_session_id ON entity_extraction_history(session_id);
CREATE INDEX IF NOT EXISTS idx_entity_extraction_user_id ON entity_extraction_history(user_id);
CREATE INDEX IF NOT EXISTS idx_entity_extraction_created_at ON entity_extraction_history(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_entity_extraction_status ON entity_extraction_history(extraction_status);

-- ============================================
-- RAG Query History Table
-- Tracks all RAG queries with documents used and results
-- ============================================
CREATE TABLE IF NOT EXISTS rag_query_history (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    query_id VARCHAR(255) UNIQUE NOT NULL,
    session_id UUID NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
    user_id VARCHAR(255) NOT NULL,
    message_id VARCHAR(255),  -- Link to chat_messages if applicable

    -- Query details
    query_text TEXT NOT NULL,
    query_type VARCHAR(50),  -- 'semantic_search', 'knowledge_graph', 'hybrid'
    intent VARCHAR(50),

    -- Results
    documents_used TEXT[],  -- Array of document_ids used for context
    chunks_retrieved INTEGER DEFAULT 0,
    entities_used TEXT[],  -- Array of entity IDs from knowledge graph

    -- Performance metrics
    retrieval_time_ms FLOAT,
    generation_time_ms FLOAT,
    total_time_ms FLOAT,

    -- LLM usage
    llm_provider VARCHAR(50),
    llm_model VARCHAR(100),
    tokens_used INTEGER,

    -- Results
    response_text TEXT,
    response_quality_score FLOAT,  -- Optional quality metric
    sources JSONB DEFAULT '[]',

    -- User feedback
    user_rating INTEGER,  -- 1-5 stars, thumbs up/down, etc.
    user_feedback TEXT,

    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_rag_query_query_id ON rag_query_history(query_id);
CREATE INDEX IF NOT EXISTS idx_rag_query_session_id ON rag_query_history(session_id);
CREATE INDEX IF NOT EXISTS idx_rag_query_user_id ON rag_query_history(user_id);
CREATE INDEX IF NOT EXISTS idx_rag_query_message_id ON rag_query_history(message_id);
CREATE INDEX IF NOT EXISTS idx_rag_query_created_at ON rag_query_history(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_rag_query_documents_used ON rag_query_history USING GIN(documents_used);

-- ============================================
-- Update Triggers
-- ============================================
DROP TRIGGER IF EXISTS update_kg_snapshots_updated_at ON knowledge_graph_snapshots;
CREATE TRIGGER update_kg_snapshots_updated_at
    BEFORE UPDATE ON knowledge_graph_snapshots
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- Helper Views
-- ============================================

-- Session knowledge graph timeline
CREATE OR REPLACE VIEW session_kg_timeline AS
SELECT
    kgs.session_id,
    kgs.snapshot_id,
    kgs.title,
    kgs.nodes_count,
    kgs.edges_count,
    kgs.triggered_by,
    kgs.created_at,
    cs.session_id as session_string_id,
    cs.user_id
FROM knowledge_graph_snapshots kgs
JOIN chat_sessions cs ON kgs.session_id = cs.id
ORDER BY kgs.created_at DESC;

-- Document extraction summary
CREATE OR REPLACE VIEW document_extraction_summary AS
SELECT
    d.document_id,
    d.filename,
    d.session_id,
    COUNT(eeh.id) as extraction_count,
    SUM(eeh.entities_extracted) as total_entities,
    SUM(eeh.relationships_extracted) as total_relationships,
    MAX(eeh.completed_at) as last_extraction_at
FROM documents d
LEFT JOIN entity_extraction_history eeh ON d.document_id = eeh.document_id
GROUP BY d.document_id, d.filename, d.session_id;

-- RAG usage analytics
CREATE OR REPLACE VIEW rag_usage_analytics AS
SELECT
    user_id,
    DATE(created_at) as query_date,
    COUNT(*) as total_queries,
    AVG(total_time_ms) as avg_response_time_ms,
    SUM(chunks_retrieved) as total_chunks_retrieved,
    AVG(user_rating) as avg_user_rating,
    SUM(tokens_used) as total_tokens_used
FROM rag_query_history
GROUP BY user_id, DATE(created_at)
ORDER BY query_date DESC;

-- Log success
DO $$
BEGIN
    RAISE NOTICE 'Knowledge graph history schema initialized successfully';
END $$;
