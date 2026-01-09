-- Human-in-the-Loop (HIL) Approvals Schema
-- This table stores approval requests for critical tool operations

CREATE TABLE IF NOT EXISTS hil_approvals (
    approval_id VARCHAR(255) PRIMARY KEY,
    agent_id VARCHAR(255) NOT NULL,
    user_id VARCHAR(255) NOT NULL,
    session_id VARCHAR(255) NOT NULL,
    tool_name VARCHAR(255) NOT NULL,
    tool_arguments JSONB NOT NULL DEFAULT '{}',
    status VARCHAR(50) NOT NULL DEFAULT 'pending',  -- pending, approved, rejected, timeout
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    responded_at TIMESTAMP WITH TIME ZONE,
    timeout_seconds INTEGER DEFAULT 300,
    expires_at TIMESTAMP WITH TIME ZONE,
    metadata JSONB DEFAULT '{}',
    response_metadata JSONB DEFAULT '{}'
);

-- Indexes for fast lookups
CREATE INDEX IF NOT EXISTS idx_hil_approvals_agent_id ON hil_approvals(agent_id);
CREATE INDEX IF NOT EXISTS idx_hil_approvals_user_id ON hil_approvals(user_id);
CREATE INDEX IF NOT EXISTS idx_hil_approvals_session_id ON hil_approvals(session_id);
CREATE INDEX IF NOT EXISTS idx_hil_approvals_status ON hil_approvals(status);
CREATE INDEX IF NOT EXISTS idx_hil_approvals_expires_at ON hil_approvals(expires_at);

-- Add foreign key constraint if dynamic_agents table exists
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'dynamic_agents') THEN
        -- Check if constraint already exists
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.table_constraints 
            WHERE constraint_name = 'hil_approvals_agent_id_fkey'
        ) THEN
            ALTER TABLE hil_approvals 
            ADD CONSTRAINT hil_approvals_agent_id_fkey 
            FOREIGN KEY (agent_id) REFERENCES dynamic_agents(agent_id) ON DELETE CASCADE;
        END IF;
    END IF;
END $$;

