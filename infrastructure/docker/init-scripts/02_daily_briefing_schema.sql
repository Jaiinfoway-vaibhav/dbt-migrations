-- ============================================
-- Daily Briefing & Intelligence System Schema
-- Extends the base schema for comprehensive activity tracking
-- ============================================

-- ============================================
-- Daily Briefing Snapshots
-- Stores aggregated data for each 24-hour period
-- ============================================
CREATE TABLE IF NOT EXISTS daily_briefings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id VARCHAR(255) NOT NULL,
    briefing_date DATE NOT NULL,
    time_range_start TIMESTAMP WITH TIME ZONE NOT NULL,
    time_range_end TIMESTAMP WITH TIME ZONE NOT NULL,

    -- Aggregated counts
    summary JSONB NOT NULL DEFAULT '{
        "counts": {
            "total_emails": 0,
            "unread_emails": 0,
            "urgent_emails": 0,
            "total_messages": 0,
            "mentions": 0,
            "tasks": 0,
            "high_priority_tasks": 0,
            "completed_tasks": 0,
            "meetings": 0,
            "documents": 0,
            "commits": 0,
            "pull_requests": 0
        },
        "sentiment": {
            "positive": 0,
            "neutral": 0,
            "negative": 0
        },
        "top_topics": [],
        "key_people": []
    }',

    -- Raw data references (IDs only for quick access)
    data_snapshot JSONB NOT NULL DEFAULT '{
        "emails": [],
        "messages": [],
        "tasks": [],
        "meetings": [],
        "documents": [],
        "github_activity": []
    }',

    -- Generated insights
    insights JSONB DEFAULT '{
        "priorities": [],
        "risks": [],
        "opportunities": [],
        "recommendations": []
    }',

    -- Processing metadata
    status VARCHAR(50) DEFAULT 'processing',
    processing_time_ms INTEGER,
    error_message TEXT,

    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    UNIQUE(user_id, briefing_date)
);

CREATE INDEX IF NOT EXISTS idx_daily_briefings_user_date ON daily_briefings(user_id, briefing_date DESC);
CREATE INDEX IF NOT EXISTS idx_daily_briefings_status ON daily_briefings(status);
CREATE INDEX IF NOT EXISTS idx_daily_briefings_time_range ON daily_briefings(time_range_start, time_range_end);

-- ============================================
-- Activity Stream
-- Unified log of all user activities across tools
-- ============================================
CREATE TABLE IF NOT EXISTS activity_stream (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id VARCHAR(255) NOT NULL,
    activity_id VARCHAR(500) UNIQUE NOT NULL,

    -- Activity classification
    source VARCHAR(50) NOT NULL, -- gmail, zoho, slack, clickup, zoom, github
    activity_type VARCHAR(50) NOT NULL, -- email, message, task, meeting, commit, pr, issue
    category VARCHAR(50), -- communication, work, collaboration, code

    -- Core data (normalized structure)
    data JSONB NOT NULL DEFAULT '{}',

    -- Extracted entities
    entities JSONB DEFAULT '{
        "people": [],
        "projects": [],
        "documents": [],
        "topics": [],
        "mentions": []
    }',

    -- Metadata
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
    priority VARCHAR(20), -- urgent, high, normal, low
    sentiment VARCHAR(20), -- positive, neutral, negative
    is_read BOOLEAN DEFAULT false,
    is_archived BOOLEAN DEFAULT false,
    is_starred BOOLEAN DEFAULT false,

    -- For full-text search
    searchable_content TEXT,

    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    indexed_at TIMESTAMP WITH TIME ZONE
);

CREATE INDEX IF NOT EXISTS idx_activity_stream_user ON activity_stream(user_id);
CREATE INDEX IF NOT EXISTS idx_activity_stream_timestamp ON activity_stream(user_id, timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_activity_stream_source ON activity_stream(source);
CREATE INDEX IF NOT EXISTS idx_activity_stream_type ON activity_stream(activity_type);
CREATE INDEX IF NOT EXISTS idx_activity_stream_priority ON activity_stream(priority);
CREATE INDEX IF NOT EXISTS idx_activity_stream_category ON activity_stream(category);
CREATE INDEX IF NOT EXISTS idx_activity_search ON activity_stream USING GIN(to_tsvector('english', searchable_content));
CREATE INDEX IF NOT EXISTS idx_activity_entities ON activity_stream USING GIN(entities);

-- ============================================
-- Enhanced Documents Table
-- Includes email attachments, Slack uploads, shared links
-- ============================================
ALTER TABLE documents DROP CONSTRAINT IF EXISTS documents_session_id_fkey;

-- Add new columns to existing documents table
ALTER TABLE documents
    ADD COLUMN IF NOT EXISTS user_id VARCHAR(255),
    ADD COLUMN IF NOT EXISTS source VARCHAR(50) DEFAULT 'local',
    ADD COLUMN IF NOT EXISTS source_reference VARCHAR(500),
    ADD COLUMN IF NOT EXISTS activity_id UUID REFERENCES activity_stream(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS storage_path TEXT,
    ADD COLUMN IF NOT EXISTS content_text TEXT,
    ADD COLUMN IF NOT EXISTS related_to JSONB DEFAULT '{
        "emails": [],
        "messages": [],
        "tasks": [],
        "people": []
    }';

-- Create indexes for new columns
CREATE INDEX IF NOT EXISTS idx_documents_user ON documents(user_id);
CREATE INDEX IF NOT EXISTS idx_documents_source ON documents(source);
CREATE INDEX IF NOT EXISTS idx_documents_activity ON documents(activity_id);

-- ============================================
-- Entities Registry
-- Tracks all entities across the system
-- ============================================
CREATE TABLE IF NOT EXISTS entities (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    entity_id VARCHAR(500) UNIQUE NOT NULL,
    entity_type VARCHAR(50) NOT NULL, -- person, project, document, topic, tool, task, meeting

    -- Entity data
    name VARCHAR(500) NOT NULL,
    display_name VARCHAR(500),
    aliases JSONB DEFAULT '[]',

    -- Attributes (flexible storage for different entity types)
    attributes JSONB DEFAULT '{}',

    -- Statistics
    stats JSONB DEFAULT '{
        "mention_count": 0,
        "activity_count": 0,
        "last_activity": null,
        "sentiment_score": 0
    }',

    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_entities_type ON entities(entity_type);
CREATE INDEX IF NOT EXISTS idx_entities_name ON entities(name);
CREATE UNIQUE INDEX IF NOT EXISTS idx_entities_type_name ON entities(entity_type, name);

-- ============================================
-- Relationships
-- Tracks connections between entities
-- ============================================
CREATE TABLE IF NOT EXISTS relationships (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),

    -- Source and target
    source_entity_id UUID NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
    target_entity_id UUID NOT NULL REFERENCES entities(id) ON DELETE CASCADE,

    -- Relationship type
    relationship_type VARCHAR(100) NOT NULL,
    -- Types: worked_on, mentioned_in, assigned_to, created_by, shared_in,
    --        discussed_in, blocked_by, updated_by, collaborated_with

    -- Metadata
    strength FLOAT DEFAULT 1.0, -- 0.0 to 1.0
    context JSONB DEFAULT '{}',

    -- Evidence (references to activities that support this relationship)
    activity_references JSONB DEFAULT '[]',

    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    UNIQUE(source_entity_id, target_entity_id, relationship_type)
);

CREATE INDEX IF NOT EXISTS idx_relationships_source ON relationships(source_entity_id);
CREATE INDEX IF NOT EXISTS idx_relationships_target ON relationships(target_entity_id);
CREATE INDEX IF NOT EXISTS idx_relationships_type ON relationships(relationship_type);
CREATE INDEX IF NOT EXISTS idx_relationships_strength ON relationships(strength DESC);

-- ============================================
-- Insights Table
-- Stores generated insights and recommendations
-- ============================================
CREATE TABLE IF NOT EXISTS insights (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id VARCHAR(255) NOT NULL,
    insight_id VARCHAR(500) UNIQUE NOT NULL,

    -- Classification
    insight_type VARCHAR(50) NOT NULL, -- priority, risk, opportunity, recommendation
    category VARCHAR(50), -- communication, productivity, collaboration, technical
    severity VARCHAR(20), -- critical, high, medium, low

    -- Content
    title VARCHAR(500) NOT NULL,
    description TEXT NOT NULL,
    recommendation TEXT,

    -- Supporting data
    evidence JSONB DEFAULT '{
        "activities": [],
        "entities": [],
        "metrics": {}
    }',

    -- User actions
    status VARCHAR(50) DEFAULT 'new', -- new, viewed, acted_on, dismissed
    user_action JSONB DEFAULT '{}',

    -- Metadata
    generated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    expires_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_insights_user ON insights(user_id);
CREATE INDEX IF NOT EXISTS idx_insights_type ON insights(insight_type);
CREATE INDEX IF NOT EXISTS idx_insights_status ON insights(status);
CREATE INDEX IF NOT EXISTS idx_insights_generated ON insights(generated_at DESC);

-- ============================================
-- Activity Attachments
-- Tracks file attachments across all activities
-- ============================================
CREATE TABLE IF NOT EXISTS activity_attachments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    activity_id UUID NOT NULL REFERENCES activity_stream(id) ON DELETE CASCADE,
    document_id UUID REFERENCES documents(id) ON DELETE SET NULL,

    -- Attachment info
    filename VARCHAR(500) NOT NULL,
    file_type VARCHAR(50),
    file_size_bytes BIGINT,
    mime_type VARCHAR(100),

    -- Storage
    storage_path TEXT,
    download_url TEXT,
    is_downloaded BOOLEAN DEFAULT false,

    -- Metadata
    metadata JSONB DEFAULT '{}',

    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_attachments_activity ON activity_attachments(activity_id);
CREATE INDEX IF NOT EXISTS idx_attachments_document ON activity_attachments(document_id);

-- ============================================
-- Update Triggers
-- ============================================
DROP TRIGGER IF EXISTS update_daily_briefings_updated_at ON daily_briefings;
CREATE TRIGGER update_daily_briefings_updated_at
    BEFORE UPDATE ON daily_briefings
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_entities_updated_at ON entities;
CREATE TRIGGER update_entities_updated_at
    BEFORE UPDATE ON entities
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_relationships_updated_at ON relationships;
CREATE TRIGGER update_relationships_updated_at
    BEFORE UPDATE ON relationships
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_insights_updated_at ON insights;
CREATE TRIGGER update_insights_updated_at
    BEFORE UPDATE ON insights
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- Useful Views
-- ============================================

-- Recent activity summary by source
CREATE OR REPLACE VIEW activity_summary_by_source AS
SELECT
    user_id,
    source,
    activity_type,
    DATE(timestamp) as activity_date,
    COUNT(*) as activity_count,
    COUNT(CASE WHEN priority = 'urgent' THEN 1 END) as urgent_count,
    COUNT(CASE WHEN priority = 'high' THEN 1 END) as high_priority_count,
    COUNT(CASE WHEN is_read = false THEN 1 END) as unread_count
FROM activity_stream
GROUP BY user_id, source, activity_type, DATE(timestamp);

-- Entity popularity (most mentioned/active)
CREATE OR REPLACE VIEW popular_entities AS
SELECT
    e.*,
    (e.stats->>'mention_count')::integer as mention_count,
    (e.stats->>'activity_count')::integer as activity_count
FROM entities e
ORDER BY (e.stats->>'mention_count')::integer DESC;

-- Active insights requiring attention
CREATE OR REPLACE VIEW active_insights AS
SELECT
    i.*,
    (SELECT COUNT(DISTINCT elem) FROM jsonb_array_elements_text(i.evidence->'activities') elem) as evidence_count
FROM insights i
WHERE i.status IN ('new', 'viewed')
  AND (i.expires_at IS NULL OR i.expires_at > NOW())
ORDER BY
    CASE i.severity
        WHEN 'critical' THEN 1
        WHEN 'high' THEN 2
        WHEN 'medium' THEN 3
        WHEN 'low' THEN 4
    END,
    i.generated_at DESC;

-- ============================================
-- Helper Functions
-- ============================================

-- Function to get activities for a date range
CREATE OR REPLACE FUNCTION get_activities_for_period(
    p_user_id VARCHAR,
    p_start_time TIMESTAMP WITH TIME ZONE,
    p_end_time TIMESTAMP WITH TIME ZONE
)
RETURNS TABLE (
    activity_id VARCHAR,
    source VARCHAR,
    activity_type VARCHAR,
    activity_timestamp TIMESTAMP WITH TIME ZONE,
    data JSONB
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        a.activity_id,
        a.source,
        a.activity_type,
        a.timestamp,
        a.data
    FROM activity_stream a
    WHERE a.user_id = p_user_id
      AND a.timestamp >= p_start_time
      AND a.timestamp < p_end_time
    ORDER BY a.timestamp DESC;
END;
$$ LANGUAGE plpgsql;

-- Function to update entity stats
CREATE OR REPLACE FUNCTION update_entity_stats(
    p_entity_id VARCHAR,
    p_increment_mentions INTEGER DEFAULT 0,
    p_increment_activities INTEGER DEFAULT 0
)
RETURNS VOID AS $$
BEGIN
    UPDATE entities
    SET
        stats = jsonb_set(
            jsonb_set(
                jsonb_set(
                    stats,
                    '{mention_count}',
                    to_jsonb((COALESCE((stats->>'mention_count')::integer, 0) + p_increment_mentions))
                ),
                '{activity_count}',
                to_jsonb((COALESCE((stats->>'activity_count')::integer, 0) + p_increment_activities))
            ),
            '{last_activity}',
            to_jsonb(NOW())
        ),
        updated_at = NOW()
    WHERE entity_id = p_entity_id;
END;
$$ LANGUAGE plpgsql;

-- ============================================
-- Indexes for Performance
-- ============================================

-- Composite indexes for common dashboard queries
CREATE INDEX IF NOT EXISTS idx_activity_user_time_type
    ON activity_stream(user_id, timestamp DESC, activity_type);

CREATE INDEX IF NOT EXISTS idx_activity_user_source_time
    ON activity_stream(user_id, source, timestamp DESC);

CREATE INDEX IF NOT EXISTS idx_activity_user_priority_time
    ON activity_stream(user_id, priority, timestamp DESC)
    WHERE priority IN ('urgent', 'high');

-- Index for unread items
CREATE INDEX IF NOT EXISTS idx_activity_unread
    ON activity_stream(user_id, is_read, timestamp DESC)
    WHERE is_read = false;

-- ============================================
-- Sample Data (for development)
-- ============================================

-- Uncomment for development/testing
-- INSERT INTO entities (entity_id, entity_type, name, display_name) VALUES
--     ('person_sarah', 'person', 'sarah@company.com', 'Sarah Chen'),
--     ('person_mike', 'person', 'mike@company.com', 'Mike Chen'),
--     ('project_atlas', 'project', 'Project Atlas', 'Project Atlas'),
--     ('topic_budget', 'topic', 'budget', 'Budget'),
--     ('tool_slack', 'tool', 'slack', 'Slack')
-- ON CONFLICT (entity_id) DO NOTHING;

-- ============================================
-- Permissions & Security
-- ============================================

-- Grant necessary permissions (adjust as needed)
-- GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO your_app_user;
-- GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO your_app_user;

-- Row-level security (optional, for multi-tenant setup)
-- ALTER TABLE activity_stream ENABLE ROW LEVEL SECURITY;
-- CREATE POLICY activity_stream_user_isolation ON activity_stream
--     USING (user_id = current_setting('app.current_user_id', TRUE));

