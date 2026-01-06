-- Agent Files Schema Migration
-- Adds support for per-agent file uploads during chat

-- Agent Files (for file uploads during chat)
CREATE TABLE IF NOT EXISTS agent_files (
    file_id VARCHAR(255) PRIMARY KEY,
    agent_id VARCHAR(255) REFERENCES dynamic_agents(agent_id) ON DELETE CASCADE,
    user_id VARCHAR(255) NOT NULL,
    session_id VARCHAR(255),  -- Optional: associate with chat session
    filename VARCHAR(255) NOT NULL,
    file_type VARCHAR(50) NOT NULL,  -- pdf, docx, txt, jpg, png, etc.
    file_path TEXT NOT NULL,  -- Storage path
    extracted_text TEXT,  -- Extracted text content
    file_size INTEGER,  -- Size in bytes
    mime_type VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    metadata JSONB DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_agent_files_agent_id ON agent_files(agent_id);
CREATE INDEX IF NOT EXISTS idx_agent_files_user_id ON agent_files(user_id);
CREATE INDEX IF NOT EXISTS idx_agent_files_session_id ON agent_files(session_id);

