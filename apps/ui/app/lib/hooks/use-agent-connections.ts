/**
 * TanStack Query hooks for managing agent connection mappings.
 */

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
    getAgentConnections,
    setAgentConnection,
    removeAgentConnection,
    type AgentConnection,
    type AgentConnectionRequest,
} from "@/lib/api/agent-connections";

// Query Keys
export const agentConnectionKeys = {
    all: ["agent-connections"] as const,
    agent: (agentId: string) => [...agentConnectionKeys.all, agentId] as const,
};

/**
 * Hook to get all connection mappings for an agent
 */
export function useAgentConnections(agentId: string | null, userId?: string) {
    return useQuery<AgentConnection[]>({
        queryKey: agentConnectionKeys.agent(agentId || ""),
        queryFn: () => {
            if (!agentId) throw new Error("Agent ID is required");
            return getAgentConnections(agentId, userId);
        },
        enabled: !!agentId && !!userId,
        staleTime: 30000, // 30 seconds
    });
}

/**
 * Hook to set a connection mapping for an agent
 */
export function useSetAgentConnection(agentId: string | null, userId?: string) {
    const queryClient = useQueryClient();

    return useMutation({
        mutationFn: (connection: AgentConnectionRequest) => {
            if (!agentId) throw new Error("Agent ID is required");
            return setAgentConnection(agentId, connection, userId);
        },
        onSuccess: () => {
            if (agentId) {
                queryClient.invalidateQueries({ queryKey: agentConnectionKeys.agent(agentId) });
            }
        },
    });
}

/**
 * Hook to remove a connection mapping for an agent
 */
export function useRemoveAgentConnection(agentId: string | null, userId?: string) {
    const queryClient = useQueryClient();

    return useMutation({
        mutationFn: (mcpServerName: string) => {
            if (!agentId) throw new Error("Agent ID is required");
            return removeAgentConnection(agentId, mcpServerName, userId);
        },
        onSuccess: () => {
            if (agentId) {
                queryClient.invalidateQueries({ queryKey: agentConnectionKeys.agent(agentId) });
            }
        },
    });
}

