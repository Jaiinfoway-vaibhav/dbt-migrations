-- Migration Tracker Table
-- Tracks which migrations have been applied to the database
CREATE TABLE IF NOT EXISTS schema_migrations (
    migration_name VARCHAR(255) PRIMARY KEY,
    applied_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    checksum VARCHAR(64)  -- Optional: hash of migration file for verification
);

CREATE INDEX IF NOT EXISTS idx_schema_migrations_applied_at ON schema_migrations(applied_at);

-- Function to check if a migration has been applied
CREATE OR REPLACE FUNCTION migration_applied(p_migration_name VARCHAR(255))
RETURNS BOOLEAN AS $$
BEGIN
    RETURN EXISTS (
        SELECT 1 FROM schema_migrations 
        WHERE migration_name = p_migration_name
    );
END;
$$ LANGUAGE plpgsql;

-- Function to mark a migration as applied
CREATE OR REPLACE FUNCTION mark_migration_applied(p_migration_name VARCHAR(255), p_checksum VARCHAR(64) DEFAULT NULL)
RETURNS VOID AS $$
BEGIN
    INSERT INTO schema_migrations (migration_name, checksum)
    VALUES (p_migration_name, p_checksum)
    ON CONFLICT (migration_name) DO NOTHING;
END;
$$ LANGUAGE plpgsql;

