/**
 * React hooks for MCP Gateway operations.
 * Provides data fetching, caching, and state management for MCP servers and tools.
 */

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  listServers,
  getServerDetails,
  listAllTools,
  getServerTools,
  getToolInfo,
  searchTools,
  checkHealth,
  MCPServer,
  MCPServerDetails,
  MCPTool,
} from "@/lib/api/mcp-gateway";

/**
 * Hook to fetch and cache all MCP servers
 */
export function useMCPServers() {
  return useQuery<MCPServer[]>({
    queryKey: ["mcp", "servers"],
    queryFn: listServers,
    staleTime: 30000, // Consider data stale after 30 seconds
    refetchInterval: 60000, // Refetch every minute
  });
}

/**
 * Hook to fetch detailed information about a specific MCP server
 */
export function useMCPServerDetails(serverName: string | null) {
  return useQuery<MCPServerDetails>({
    queryKey: ["mcp", "servers", serverName],
    queryFn: () => {
      if (!serverName) throw new Error("Server name is required");
      return getServerDetails(serverName);
    },
    enabled: !!serverName,
    staleTime: 30000,
  });
}

/**
 * Hook to fetch all tools across all servers
 */
export function useMCPTools() {
  return useQuery<MCPTool[]>({
    queryKey: ["mcp", "tools"],
    queryFn: listAllTools,
    // staleTime: 30000,
    // refetchInterval: 60000,
  });
}

/**
 * Hook to fetch tools for a specific server
 */
export function useMCPServerTools(serverName: string | null) {
  return useQuery<MCPTool[]>({
    queryKey: ["mcp", "servers", serverName, "tools"],
    queryFn: () => {
      if (!serverName) throw new Error("Server name is required");
      return getServerTools(serverName);
    },
    enabled: !!serverName,
    staleTime: 30000,
  });
}

/**
 * Hook to get information about a specific tool
 */
export function useMCPToolInfo(serverName: string | null, toolName: string | null) {
  return useQuery<MCPTool | null>({
    queryKey: ["mcp", "servers", serverName, "tools", toolName],
    queryFn: () => {
      if (!serverName || !toolName) throw new Error("Server name and tool name are required");
      return getToolInfo(serverName, toolName);
    },
    enabled: !!serverName && !!toolName,
    staleTime: 30000,
  });
}

/**
 * Hook to search tools
 */
export function useMCPToolSearch(query: string) {
  return useQuery<MCPTool[]>({
    queryKey: ["mcp", "tools", "search", query],
    queryFn: () => searchTools(query),
    enabled: query.length > 0,
    staleTime: 10000,
  });
}

/**
 * Hook to check MCP Gateway health
 */
export function useMCPHealth() {
  return useQuery<{ status: string; servers: number }>({
    queryKey: ["mcp", "health"],
    queryFn: checkHealth,
    refetchInterval: 30000, // Check health every 30 seconds
    staleTime: 10000,
  });
}

/**
 * Hook to invalidate MCP cache
 */
export function useMCPCacheInvalidation() {
  const queryClient = useQueryClient();

  return {
    invalidateServers: () => {
      queryClient.invalidateQueries({ queryKey: ["mcp", "servers"] });
    },
    invalidateServer: (serverName: string) => {
      queryClient.invalidateQueries({ queryKey: ["mcp", "servers", serverName] });
    },
    invalidateTools: () => {
      queryClient.invalidateQueries({ queryKey: ["mcp", "tools"] });
    },
    invalidateAll: () => {
      queryClient.invalidateQueries({ queryKey: ["mcp"] });
    },
  };
}

