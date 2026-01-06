-- Human-in-the-Loop (HIL) Approvals Table
-- Stores pending approval requests for critical agent actions

CREATE TABLE IF NOT EXISTS hil_approvals (
    approval_id VARCHAR(255) PRIMARY KEY,
    agent_id VARCHAR(255) REFERENCES dynamic_agents(agent_id) ON DELETE CASCADE,
    user_id VARCHAR(255) NOT NULL,
    session_id VARCHAR(255) NOT NULL,
    tool_name VARCHAR(255) NOT NULL,
    tool_arguments JSONB NOT NULL DEFAULT '{}',
    status VARCHAR(50) NOT NULL DEFAULT 'pending',  -- pending, approved, rejected, timeout
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    responded_at TIMESTAMP,
    timeout_seconds INTEGER DEFAULT 300,  -- 5 minutes default
    expires_at TIMESTAMP,  -- calculated: created_at + timeout_seconds
    metadata JSONB DEFAULT '{}',  -- context, reasoning, tool description, etc.
    response_metadata JSONB DEFAULT '{}'  -- user feedback, rejection reason, etc.
);

CREATE INDEX IF NOT EXISTS idx_hil_approvals_agent_id ON hil_approvals(agent_id);
CREATE INDEX IF NOT EXISTS idx_hil_approvals_user_id ON hil_approvals(user_id);
CREATE INDEX IF NOT EXISTS idx_hil_approvals_session_id ON hil_approvals(session_id);
CREATE INDEX IF NOT EXISTS idx_hil_approvals_status ON hil_approvals(status);
CREATE INDEX IF NOT EXISTS idx_hil_approvals_expires_at ON hil_approvals(expires_at);

-- Function to auto-update expires_at when created_at or timeout_seconds changes
CREATE OR REPLACE FUNCTION update_hil_approval_expires_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.expires_at = NEW.created_at + (NEW.timeout_seconds || ' seconds')::INTERVAL;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_update_hil_approval_expires_at
    BEFORE INSERT OR UPDATE ON hil_approvals
    FOR EACH ROW
    EXECUTE FUNCTION update_hil_approval_expires_at();

