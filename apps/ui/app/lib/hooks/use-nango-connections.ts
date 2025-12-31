/**
 * React hook for checking Nango OAuth connection status for MCP servers.
 * Maps MCP server names to Nango provider keys and checks connection status.
 */

import { useQuery } from "@tanstack/react-query";
import { useUser } from "@clerk/nextjs";

// Mapping from MCP server names to Nango provider keys
export const MCP_TO_NANGO_PROVIDER: Record<string, string> = {
  "gmail-mcp": "google-mail",
  "zoho-mail-mcp": "zoho-mail",
  "slack-mcp": "slack",
  "github-mcp": "github",
  "microsoft-teams-mcp": "microsoft-teams",
  "zoom-mcp": "zoom",
  "google-drive-mcp": "google-drive",
  "notion-mcp": "notion",
  "jira-mcp": "jira",
  "clickup-mcp": "clickup",
  "azure-devops-mcp": "azure-devops",
  // Add more mappings as needed
};

export interface NangoConnection {
  connectionId: string;
  provider: string;
  provider_config_key: string;
  email?: string;
  created_at?: string;
  [key: string]: any;
}

/**
 * Fetch all Nango connections for the current user
 */
async function fetchConnections(userId: string): Promise<NangoConnection[]> {
  try {
    const response = await fetch(`/api/nango/connections?userId=${userId}`);
    if (!response.ok) {
      throw new Error("Failed to fetch connections");
    }
    const data = await response.json();
    return data.connections || [];
  } catch (error) {
    console.error("Failed to fetch Nango connections:", error);
    return [];
  }
}

/**
 * Hook to fetch all Nango connections for the current user
 */
export function useNangoConnections() {
  const { user } = useUser();

  return useQuery<NangoConnection[]>({
    queryKey: ["nango", "connections", user?.id],
    queryFn: () => {
      if (!user?.id) throw new Error("User ID is required");
      return fetchConnections(user.id);
    },
    enabled: !!user?.id,
    staleTime: 30000, // Consider data stale after 30 seconds
    refetchInterval: 60000, // Refetch every minute
  });
}

/**
 * Get Nango provider key for an MCP server
 */
export function getNangoProviderKey(mcpServerName: string): string | null {
  return MCP_TO_NANGO_PROVIDER[mcpServerName] || null;
}

/**
 * Check if an MCP server has an OAuth connection
 */
export function useMCPConnectionStatus(mcpServerName: string | null) {
  const { data: connections } = useNangoConnections();
  const { user } = useUser();

  if (!mcpServerName || !connections) {
    return {
      connected: false,
      connection: null,
      providerKey: null,
    };
  }

  const providerKey = getNangoProviderKey(mcpServerName);
  if (!providerKey) {
    return {
      connected: false,
      connection: null,
      providerKey: null,
    };
  }

  const connection = connections.find(
    (c) => c.provider === providerKey || c.provider_config_key === providerKey
  );

  return {
    connected: !!connection,
    connection: connection || null,
    providerKey,
  };
}

/**
 * Check connection status for multiple MCP servers
 */
export function useMCPConnectionsStatus(mcpServerNames: string[]) {
  const { data: connections } = useNangoConnections();

  if (!connections || mcpServerNames.length === 0) {
    return {};
  }

  const statusMap: Record<string, { connected: boolean; connection: NangoConnection | null; providerKey: string | null }> = {};

  mcpServerNames.forEach((serverName) => {
    const providerKey = getNangoProviderKey(serverName);
    if (!providerKey) {
      statusMap[serverName] = {
        connected: false,
        connection: null,
        providerKey: null,
      };
      return;
    }

    const connection = connections.find(
      (c) => c.provider === providerKey || c.provider_config_key === providerKey
    );

    statusMap[serverName] = {
      connected: !!connection,
      connection: connection || null,
      providerKey,
    };
  });

  return statusMap;
}

