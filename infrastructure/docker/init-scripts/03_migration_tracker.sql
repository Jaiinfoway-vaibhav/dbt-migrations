-- ============================================
-- Migration Tracker Table
-- Tracks which migrations have been applied
-- ============================================

-- Enable UUID extension if not already enabled
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Migration tracker table
CREATE TABLE IF NOT EXISTS migration_tracker (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    migration_name VARCHAR(255) NOT NULL UNIQUE,
    checksum VARCHAR(64),
    applied_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    applied_by VARCHAR(255) DEFAULT 'migration_script'
);

CREATE INDEX IF NOT EXISTS idx_migration_tracker_name ON migration_tracker(migration_name);
CREATE INDEX IF NOT EXISTS idx_migration_tracker_applied_at ON migration_tracker(applied_at);

-- Function to check if a migration has been applied
CREATE OR REPLACE FUNCTION migration_applied(migration_name_param VARCHAR(255))
RETURNS BOOLEAN AS $$
BEGIN
    RETURN EXISTS (
        SELECT 1 FROM migration_tracker 
        WHERE migration_name = migration_name_param
    );
END;
$$ LANGUAGE plpgsql;

-- Function to mark a migration as applied
CREATE OR REPLACE FUNCTION mark_migration_applied(
    migration_name_param VARCHAR(255),
    checksum_param VARCHAR(64) DEFAULT NULL
)
RETURNS VOID AS $$
BEGIN
    INSERT INTO migration_tracker (migration_name, checksum)
    VALUES (migration_name_param, checksum_param)
    ON CONFLICT (migration_name) DO UPDATE
    SET checksum = EXCLUDED.checksum,
        applied_at = NOW();
END;
$$ LANGUAGE plpgsql;

