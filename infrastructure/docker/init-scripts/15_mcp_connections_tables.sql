-- MCP User Connections Table
-- Stores per-user MCP server connections with isolation

-- Drop existing tables if they exist (for development)
DROP TABLE IF EXISTS mcp_user_connections CASCADE;
DROP TABLE IF EXISTS mcp_custom_servers CASCADE;

-- User MCP Connections
-- Links users to their specific OAuth connections for each MCP server
CREATE TABLE mcp_user_connections (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id VARCHAR(255) NOT NULL,              -- Clerk user ID
    workspace_id VARCHAR(255),                   -- Optional workspace for multi-tenant
    
    -- Server reference
    server_name VARCHAR(100) NOT NULL,           -- e.g., 'gmail-mcp', 'slack-mcp'
    provider_key VARCHAR(100) NOT NULL,          -- Nango provider key e.g., 'google-mail', 'slack'
    
    -- Connection details (from Nango)
    nango_connection_id VARCHAR(255),            -- The actual Nango connection ID
    
    -- Status
    status VARCHAR(50) DEFAULT 'connected',      -- connected, disconnected, error, expired
    last_used_at TIMESTAMP WITH TIME ZONE,
    last_error TEXT,
    
    -- User preferences
    enabled_tools TEXT[],                        -- Array of enabled tool names (null = all)
    settings JSONB DEFAULT '{}',                 -- User-specific settings
    
    -- Audit
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    -- Constraints
    UNIQUE(user_id, server_name, workspace_id),  -- One connection per server per user per workspace
    CHECK(status IN ('connected', 'disconnected', 'error', 'expired', 'pending'))
);

-- Custom MCP Servers
-- Allows users to add their own MCP servers
CREATE TABLE mcp_custom_servers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id VARCHAR(255) NOT NULL,              -- User who created this
    workspace_id VARCHAR(255),                   -- Workspace scope (null = personal)
    
    -- Server definition
    name VARCHAR(100) NOT NULL,
    display_name VARCHAR(255) NOT NULL,
    description TEXT,
    
    -- Connection method
    transport VARCHAR(50) NOT NULL,              -- http, stdio, sse, websocket
    endpoint VARCHAR(500),                       -- URL for HTTP transport
    command VARCHAR(500),                        -- Command for stdio transport
    args TEXT[],                                 -- Arguments for stdio
    env_vars JSONB,                              -- Environment variables (encrypted)
    
    -- Authentication
    auth_type VARCHAR(50) DEFAULT 'none',        -- none, api_key, oauth2, bearer
    oauth_provider VARCHAR(100),                 -- Nango provider key if OAuth
    api_key_header VARCHAR(100),                 -- Header name for API key
    
    -- Tools (discovered or manually provided)
    tools JSONB DEFAULT '[]',                    -- Array of tool definitions
    resources JSONB DEFAULT '[]',                -- Array of resource definitions
    
    -- Status
    is_active BOOLEAN DEFAULT true,
    is_verified BOOLEAN DEFAULT false,           -- Admin verified
    last_health_check TIMESTAMP WITH TIME ZONE,
    health_status VARCHAR(50) DEFAULT 'unknown',
    
    -- Metadata
    metadata JSONB DEFAULT '{}',
    
    -- Audit
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    -- Constraints
    UNIQUE(owner_id, name, workspace_id),
    CHECK(transport IN ('http', 'stdio', 'sse', 'websocket')),
    CHECK(auth_type IN ('none', 'api_key', 'oauth2', 'bearer'))
);

-- Indexes for performance
CREATE INDEX idx_mcp_connections_user_id ON mcp_user_connections(user_id);
CREATE INDEX idx_mcp_connections_server_name ON mcp_user_connections(server_name);
CREATE INDEX idx_mcp_connections_status ON mcp_user_connections(status);
CREATE INDEX idx_mcp_connections_workspace ON mcp_user_connections(workspace_id) WHERE workspace_id IS NOT NULL;

CREATE INDEX idx_mcp_custom_servers_owner ON mcp_custom_servers(owner_id);
CREATE INDEX idx_mcp_custom_servers_workspace ON mcp_custom_servers(workspace_id) WHERE workspace_id IS NOT NULL;
CREATE INDEX idx_mcp_custom_servers_active ON mcp_custom_servers(is_active) WHERE is_active = true;

-- Update trigger for updated_at
CREATE OR REPLACE FUNCTION update_mcp_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER mcp_connections_updated_at
    BEFORE UPDATE ON mcp_user_connections
    FOR EACH ROW
    EXECUTE FUNCTION update_mcp_updated_at();

CREATE TRIGGER mcp_custom_servers_updated_at
    BEFORE UPDATE ON mcp_custom_servers
    FOR EACH ROW
    EXECUTE FUNCTION update_mcp_updated_at();

-- Comments
COMMENT ON TABLE mcp_user_connections IS 'User-specific MCP server connections with OAuth credentials isolation';
COMMENT ON TABLE mcp_custom_servers IS 'Custom MCP servers added by users';
COMMENT ON COLUMN mcp_user_connections.nango_connection_id IS 'Reference to Nango connection for OAuth token management';
COMMENT ON COLUMN mcp_user_connections.enabled_tools IS 'Whitelist of tools user has enabled (null means all tools)';

