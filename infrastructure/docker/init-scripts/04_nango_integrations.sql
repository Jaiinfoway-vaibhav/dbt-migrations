-- ============================================
-- Nango Integrations Schema
-- Tables for managing OAuth connections and integration data
-- ============================================

-- ============================================
-- Integration Connections Table
-- Stores OAuth connections via Nango
-- ============================================
CREATE TABLE IF NOT EXISTS integration_connections (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    connection_id VARCHAR(255) UNIQUE NOT NULL,
    user_id VARCHAR(255) NOT NULL,
    provider VARCHAR(100) NOT NULL, -- 'gmail', 'calendar', 'slack', 'github', 'zoom', etc.
    nango_connection_id VARCHAR(255), -- Nango's internal connection ID
    status VARCHAR(50) DEFAULT 'active', -- 'active', 'expired', 'revoked', 'error'
    scopes TEXT[], -- OAuth scopes granted
    metadata JSONB DEFAULT '{}',
    last_sync_at TIMESTAMP WITH TIME ZONE,
    sync_status VARCHAR(50), -- 'success', 'failed', 'in_progress'
    sync_error TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    expires_at TIMESTAMP WITH TIME ZONE
);

CREATE INDEX IF NOT EXISTS idx_connections_connection_id ON integration_connections(connection_id);
CREATE INDEX IF NOT EXISTS idx_connections_user_id ON integration_connections(user_id);
CREATE INDEX IF NOT EXISTS idx_connections_provider ON integration_connections(provider);
CREATE INDEX IF NOT EXISTS idx_connections_status ON integration_connections(status);
CREATE INDEX IF NOT EXISTS idx_connections_nango_id ON integration_connections(nango_connection_id);

-- Update trigger for integration_connections
DROP TRIGGER IF EXISTS update_integration_connections_updated_at ON integration_connections;
CREATE TRIGGER update_integration_connections_updated_at
    BEFORE UPDATE ON integration_connections
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- Sync History Table
-- Tracks data synchronization from integrations
-- ============================================
CREATE TABLE IF NOT EXISTS integration_sync_history (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    sync_id VARCHAR(255) UNIQUE NOT NULL,
    connection_id VARCHAR(255) NOT NULL REFERENCES integration_connections(connection_id) ON DELETE CASCADE,
    user_id VARCHAR(255) NOT NULL,
    provider VARCHAR(100) NOT NULL,
    sync_type VARCHAR(100) NOT NULL, -- 'full', 'incremental', 'manual'
    status VARCHAR(50) DEFAULT 'in_progress', -- 'in_progress', 'completed', 'failed', 'partial'
    items_synced INTEGER DEFAULT 0,
    items_failed INTEGER DEFAULT 0,
    error_message TEXT,
    started_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    completed_at TIMESTAMP WITH TIME ZONE,
    metadata JSONB DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_sync_history_sync_id ON integration_sync_history(sync_id);
CREATE INDEX IF NOT EXISTS idx_sync_history_connection_id ON integration_sync_history(connection_id);
CREATE INDEX IF NOT EXISTS idx_sync_history_user_id ON integration_sync_history(user_id);
CREATE INDEX IF NOT EXISTS idx_sync_history_provider ON integration_sync_history(provider);
CREATE INDEX IF NOT EXISTS idx_sync_history_status ON integration_sync_history(status);
CREATE INDEX IF NOT EXISTS idx_sync_history_started_at ON integration_sync_history(started_at DESC);

-- ============================================
-- Integration Webhooks Table
-- Stores webhook events from integrations
-- ============================================
CREATE TABLE IF NOT EXISTS integration_webhooks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    webhook_id VARCHAR(255) UNIQUE NOT NULL,
    connection_id VARCHAR(255) REFERENCES integration_connections(connection_id) ON DELETE SET NULL,
    user_id VARCHAR(255),
    provider VARCHAR(100) NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    payload JSONB NOT NULL,
    processed BOOLEAN DEFAULT FALSE,
    processed_at TIMESTAMP WITH TIME ZONE,
    error_message TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_webhooks_webhook_id ON integration_webhooks(webhook_id);
CREATE INDEX IF NOT EXISTS idx_webhooks_connection_id ON integration_webhooks(connection_id);
CREATE INDEX IF NOT EXISTS idx_webhooks_user_id ON integration_webhooks(user_id);
CREATE INDEX IF NOT EXISTS idx_webhooks_provider ON integration_webhooks(provider);
CREATE INDEX IF NOT EXISTS idx_webhooks_event_type ON integration_webhooks(event_type);
CREATE INDEX IF NOT EXISTS idx_webhooks_processed ON integration_webhooks(processed);
CREATE INDEX IF NOT EXISTS idx_webhooks_created_at ON integration_webhooks(created_at DESC);

-- ============================================
-- Helper Views
-- ============================================

-- Active connections view
CREATE OR REPLACE VIEW active_connections AS
SELECT
    connection_id,
    user_id,
    provider,
    status,
    last_sync_at,
    created_at
FROM integration_connections
WHERE status = 'active'
ORDER BY provider, created_at DESC;

-- Recent sync activity
CREATE OR REPLACE VIEW recent_sync_activity AS
SELECT
    ish.sync_id,
    ish.user_id,
    ish.provider,
    ish.sync_type,
    ish.status,
    ish.items_synced,
    ish.started_at,
    ish.completed_at,
    ic.connection_id
FROM integration_sync_history ish
LEFT JOIN integration_connections ic ON ish.connection_id = ic.connection_id
WHERE ish.started_at >= NOW() - INTERVAL '7 days'
ORDER BY ish.started_at DESC;

-- Unprocessed webhooks
CREATE OR REPLACE VIEW unprocessed_webhooks AS
SELECT
    webhook_id,
    user_id,
    provider,
    event_type,
    created_at
FROM integration_webhooks
WHERE processed = FALSE
ORDER BY created_at ASC;

-- Log success
DO $$
BEGIN
    RAISE NOTICE 'Nango integrations schema initialized successfully';
END $$;
