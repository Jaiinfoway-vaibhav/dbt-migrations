/**
 * API client for MCP Gateway service.
 * Handles all interactions with MCP servers, tools, and resources.
 */

import axios, { AxiosInstance } from "axios";

const MCP_GATEWAY_URL = process.env.NEXT_PUBLIC_MCP_GATEWAY_URL || "http://localhost:8005";

// Create axios instance for MCP Gateway API
export const mcpGatewayClient: AxiosInstance = axios.create({
  baseURL: MCP_GATEWAY_URL,
  timeout: 30000,
  headers: {
    "Content-Type": "application/json",
  },
});

// Types
export interface MCPServer {
  name: string;
  version: string;
  description: string;
  endpoint: string;
  transport: string;
  status: "available" | "degraded" | "unavailable";
  tools_count?: number;
  resources_count?: number;
  metadata?: {
    category?: string;
    requires_auth?: boolean;
    oauth_provider?: string;
    [key: string]: any;
  };
}

export interface MCPTool {
  name: string;
  description: string;
  inputSchema: {
    type: string;
    properties?: Record<string, any>;
    required?: string[];
    [key: string]: any;
  };
  server: string;
  serverName: string;
}

export interface MCPServerDetails extends MCPServer {
  tools: MCPTool[];
  resources?: Array<{
    uri: string;
    name: string;
    description?: string;
    mimeType?: string;
  }>;
}

export interface MCPResponse<T = any> {
  result?: T;
  error?: {
    code: number;
    message: string;
    data?: any;
  };
}

/**
 * List all registered MCP servers
 */
export async function listServers(): Promise<MCPServer[]> {
  try {
    const response = await mcpGatewayClient.get("/api/mcp/servers");
    return response.data.servers || [];
  } catch (error: any) {
    console.error("Failed to list MCP servers:", error);
    throw new Error(error.response?.data?.error || "Failed to fetch MCP servers");
  }
}

/**
 * Get detailed information about a specific MCP server
 */
export async function getServerDetails(serverName: string): Promise<MCPServerDetails> {
  try {
    const response = await mcpGatewayClient.get(`/api/mcp/servers/${serverName}`);
    return response.data;
  } catch (error: any) {
    console.error(`Failed to get server details for ${serverName}:`, error);
    throw new Error(error.response?.data?.error || `Failed to fetch server details for ${serverName}`);
  }
}

/**
 * List all tools across all MCP servers
 */
export async function listAllTools(): Promise<MCPTool[]> {
  try {
    const response = await mcpGatewayClient.get("/api/mcp/tools");
    return response.data.tools || [];
  } catch (error: any) {
    console.error("Failed to list MCP tools:", error);
    throw new Error(error.response?.data?.error || "Failed to fetch MCP tools");
  }
}

/**
 * Get tools for a specific server
 */
export async function getServerTools(serverName: string): Promise<MCPTool[]> {
  try {
    const serverDetails = await getServerDetails(serverName);
    return serverDetails.tools || [];
  } catch (error: any) {
    console.error(`Failed to get tools for server ${serverName}:`, error);
    throw error;
  }
}

/**
 * Get information about a specific tool
 */
export async function getToolInfo(serverName: string, toolName: string): Promise<MCPTool | null> {
  try {
    const serverDetails = await getServerDetails(serverName);
    const tool = serverDetails.tools?.find((t) => t.name === toolName);
    return tool || null;
  } catch (error: any) {
    console.error(`Failed to get tool info for ${serverName}/${toolName}:`, error);
    throw error;
  }
}

/**
 * Search tools by name or description
 */
export async function searchTools(query: string): Promise<MCPTool[]> {
  try {
    const allTools = await listAllTools();
    const lowerQuery = query.toLowerCase();
    return allTools.filter(
      (tool) =>
        tool.name.toLowerCase().includes(lowerQuery) ||
        tool.description?.toLowerCase().includes(lowerQuery) ||
        tool.serverName?.toLowerCase().includes(lowerQuery)
    );
  } catch (error: any) {
    console.error("Failed to search tools:", error);
    throw error;
  }
}

/**
 * Check health status of MCP Gateway
 */
export async function checkHealth(): Promise<{ status: string; servers: number }> {
  try {
    const response = await mcpGatewayClient.get("/health");
    return response.data;
  } catch (error: any) {
    console.error("Failed to check MCP Gateway health:", error);
    throw new Error("MCP Gateway is unavailable");
  }
}

