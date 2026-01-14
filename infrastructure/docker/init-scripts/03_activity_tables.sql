-- ============================================
-- Activity Stream and Intelligence Tables
-- Tables for activity tracking, insights, and daily briefings
-- ============================================

-- ============================================
-- Activity Stream Table
-- Stores all user activities from various sources
-- ============================================
CREATE TABLE IF NOT EXISTS activity_stream (
    id SERIAL PRIMARY KEY,
    activity_id VARCHAR(255) UNIQUE NOT NULL,
    user_id VARCHAR(255) NOT NULL,
    source VARCHAR(100) NOT NULL, -- 'gmail', 'calendar', 'slack', 'github', 'manual', etc.
    activity_type VARCHAR(100) NOT NULL,
    category VARCHAR(100), -- 'work', 'personal', 'meeting', 'email', etc.
    title TEXT,
    description TEXT,
    data JSONB DEFAULT '{}',
    entities JSONB DEFAULT '{}',
    sentiment FLOAT,
    priority VARCHAR(50) DEFAULT 'normal',
    status VARCHAR(50) DEFAULT 'active',
    is_read BOOLEAN DEFAULT FALSE,
    searchable_content TEXT, -- Full-text searchable content for queries
    metadata JSONB DEFAULT '{}', -- Additional metadata (snooze, tags, etc.)
    timestamp TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_activity_stream_activity_id ON activity_stream(activity_id);
CREATE INDEX IF NOT EXISTS idx_activity_stream_user_id ON activity_stream(user_id);
CREATE INDEX IF NOT EXISTS idx_activity_stream_source ON activity_stream(source);
CREATE INDEX IF NOT EXISTS idx_activity_stream_type ON activity_stream(activity_type);
CREATE INDEX IF NOT EXISTS idx_activity_stream_category ON activity_stream(category);
CREATE INDEX IF NOT EXISTS idx_activity_stream_timestamp ON activity_stream(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_activity_stream_created_at ON activity_stream(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_activity_stream_status ON activity_stream(status);
CREATE INDEX IF NOT EXISTS idx_activity_stream_priority ON activity_stream(priority);
CREATE INDEX IF NOT EXISTS idx_activity_stream_is_read ON activity_stream(is_read);

-- GIN index for JSONB columns for faster queries
CREATE INDEX IF NOT EXISTS idx_activity_stream_data ON activity_stream USING GIN(data);
CREATE INDEX IF NOT EXISTS idx_activity_stream_entities ON activity_stream USING GIN(entities);
CREATE INDEX IF NOT EXISTS idx_activity_stream_metadata ON activity_stream USING GIN(metadata);

-- Full-text search index for searchable_content
CREATE INDEX IF NOT EXISTS idx_activity_stream_searchable_content ON activity_stream USING GIN(to_tsvector('english', COALESCE(searchable_content, '')));

-- ============================================
-- Insights Table
-- AI-generated insights about user activities
-- ============================================
CREATE TABLE IF NOT EXISTS insights (
    id SERIAL PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    insight_id VARCHAR(255) NOT NULL UNIQUE,
    insight_type VARCHAR(100) NOT NULL, -- 'pattern', 'anomaly', 'recommendation', 'summary', etc.
    category VARCHAR(100), -- 'productivity', 'communication', 'workflow', 'time_management', etc.
    title TEXT NOT NULL,
    description TEXT,
    confidence FLOAT DEFAULT 0.0, -- 0.0 to 1.0
    priority VARCHAR(50) DEFAULT 'normal', -- 'low', 'normal', 'high', 'critical'
    status VARCHAR(50) DEFAULT 'active', -- 'active', 'dismissed', 'acted_upon', 'expired'
    related_activities JSONB DEFAULT '[]', -- Array of activity_ids
    metadata JSONB DEFAULT '{}',
    generated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_insights_user_id ON insights(user_id);
CREATE INDEX IF NOT EXISTS idx_insights_insight_id ON insights(insight_id);
CREATE INDEX IF NOT EXISTS idx_insights_insight_type ON insights(insight_type);
CREATE INDEX IF NOT EXISTS idx_insights_category ON insights(category);
CREATE INDEX IF NOT EXISTS idx_insights_status ON insights(status);
CREATE INDEX IF NOT EXISTS idx_insights_priority ON insights(priority);
CREATE INDEX IF NOT EXISTS idx_insights_generated_at ON insights(generated_at DESC);
CREATE INDEX IF NOT EXISTS idx_insights_confidence ON insights(confidence);

-- GIN indexes for JSONB
CREATE INDEX IF NOT EXISTS idx_insights_related_activities ON insights USING GIN(related_activities);
CREATE INDEX IF NOT EXISTS idx_insights_metadata ON insights USING GIN(metadata);

-- ============================================
-- Daily Briefings Table
-- Stores daily compiled summaries and insights
-- ============================================
CREATE TABLE IF NOT EXISTS daily_briefings (
    id SERIAL PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    briefing_date DATE NOT NULL,
    time_range_start TIMESTAMPTZ NOT NULL,
    time_range_end TIMESTAMPTZ NOT NULL,
    summary JSONB DEFAULT '{}', -- Overall summary of the day
    data_snapshot JSONB DEFAULT '{}', -- Snapshot of key metrics and data
    insights JSONB DEFAULT '{}', -- Key insights for the day
    status VARCHAR(50) DEFAULT 'processing', -- 'processing', 'completed', 'failed'
    processing_time_ms INTEGER,
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ,
    UNIQUE(user_id, briefing_date)
);

CREATE INDEX IF NOT EXISTS idx_briefings_user_id ON daily_briefings(user_id);
CREATE INDEX IF NOT EXISTS idx_briefings_briefing_date ON daily_briefings(briefing_date DESC);
CREATE INDEX IF NOT EXISTS idx_briefings_status ON daily_briefings(status);
CREATE INDEX IF NOT EXISTS idx_briefings_created_at ON daily_briefings(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_briefings_time_range ON daily_briefings(time_range_start, time_range_end);

-- GIN indexes for JSONB
CREATE INDEX IF NOT EXISTS idx_briefings_summary ON daily_briefings USING GIN(summary);
CREATE INDEX IF NOT EXISTS idx_briefings_insights ON daily_briefings USING GIN(insights);

-- ============================================
-- Activity Context Aggregations Table
-- Stores pre-computed context aggregations for faster queries
-- ============================================
CREATE TABLE IF NOT EXISTS activity_context_aggregations (
    id SERIAL PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    aggregation_key VARCHAR(255) NOT NULL, -- e.g., 'user:date:source', 'user:week:type'
    aggregation_period VARCHAR(50) NOT NULL, -- 'hourly', 'daily', 'weekly', 'monthly'
    period_start TIMESTAMPTZ NOT NULL,
    period_end TIMESTAMPTZ NOT NULL,
    activity_count INTEGER DEFAULT 0,
    sources JSONB DEFAULT '[]', -- List of sources with counts
    activity_types JSONB DEFAULT '[]', -- List of activity types with counts
    metrics JSONB DEFAULT '{}', -- Computed metrics (avg sentiment, priority distribution, etc.)
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ,
    UNIQUE(user_id, aggregation_key, period_start)
);

CREATE INDEX IF NOT EXISTS idx_context_agg_user_id ON activity_context_aggregations(user_id);
CREATE INDEX IF NOT EXISTS idx_context_agg_key ON activity_context_aggregations(aggregation_key);
CREATE INDEX IF NOT EXISTS idx_context_agg_period ON activity_context_aggregations(aggregation_period);
CREATE INDEX IF NOT EXISTS idx_context_agg_period_start ON activity_context_aggregations(period_start DESC);

-- ============================================
-- Update Triggers
-- ============================================
DROP TRIGGER IF EXISTS update_activity_stream_updated_at ON activity_stream;
CREATE TRIGGER update_activity_stream_updated_at
    BEFORE UPDATE ON activity_stream
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_daily_briefings_updated_at ON daily_briefings;
CREATE TRIGGER update_daily_briefings_updated_at
    BEFORE UPDATE ON daily_briefings
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_context_agg_updated_at ON activity_context_aggregations;
CREATE TRIGGER update_context_agg_updated_at
    BEFORE UPDATE ON activity_context_aggregations
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- Helper Views
-- ============================================

-- Recent activities view (last 7 days)
CREATE OR REPLACE VIEW recent_activities AS
SELECT
    activity_id,
    user_id,
    source,
    activity_type,
    title,
    sentiment,
    priority,
    timestamp,
    created_at
FROM activity_stream
WHERE timestamp >= NOW() - INTERVAL '7 days'
ORDER BY timestamp DESC;

-- Active insights view
CREATE OR REPLACE VIEW active_insights AS
SELECT
    insight_id,
    user_id,
    insight_type,
    category,
    title,
    confidence,
    priority,
    status,
    generated_at
FROM insights
WHERE status = 'active'
ORDER BY priority DESC, confidence DESC, generated_at DESC;

-- Recent briefings view (last 30 days)
CREATE OR REPLACE VIEW recent_briefings AS
SELECT
    user_id,
    briefing_date,
    status,
    processing_time_ms,
    created_at
FROM daily_briefings
WHERE briefing_date >= CURRENT_DATE - INTERVAL '30 days'
ORDER BY briefing_date DESC;

-- Log success
DO $$
BEGIN
    RAISE NOTICE 'Activity and intelligence tables schema initialized successfully';
END $$;
