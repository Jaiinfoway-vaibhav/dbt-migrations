/**
 * API client for managing agent connection mappings.
 * Allows setting, getting, and removing OAuth connection mappings for agents.
 */

import { agentFactoryClient } from "./agent-factory";

export interface AgentConnection {
    mcp_server_name: string;
    provider_key: string;
    connection_id: string;
    is_active: boolean;
}

export interface AgentConnectionRequest {
    mcp_server_name: string;
    nango_provider_key: string;
    nango_connection_id: string;
}

/**
 * Get all connection mappings for an agent
 */
export async function getAgentConnections(agentId: string, userId?: string): Promise<AgentConnection[]> {
    const config = userId ? {
        params: { user_id: userId },
        headers: { "X-User-ID": userId }
    } : {};
    const response = await agentFactoryClient.get(`/api/agents/${agentId}/connections`, config);
    return response.data.connections || [];
}

/**
 * Set a connection mapping for an agent
 */
export async function setAgentConnection(
    agentId: string,
    connection: AgentConnectionRequest,
    userId?: string
): Promise<{ success: boolean; message: string }> {
    const config = userId ? {
        headers: { "X-User-ID": userId }
    } : {};
    const response = await agentFactoryClient.post(
        `/api/agents/${agentId}/connections`,
        connection,
        config
    );
    return response.data;
}

/**
 * Remove a connection mapping for an agent
 */
export async function removeAgentConnection(
    agentId: string,
    mcpServerName: string,
    userId?: string
): Promise<{ success: boolean }> {
    const config = userId ? {
        headers: { "X-User-ID": userId }
    } : {};
    const response = await agentFactoryClient.delete(
        `/api/agents/${agentId}/connections/${mcpServerName}`,
        config
    );
    return response.data;
}

