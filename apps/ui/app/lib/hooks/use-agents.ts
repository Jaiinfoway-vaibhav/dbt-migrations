/**
 * TanStack Query hooks for Agent Factory operations.
 * Provides reactive data fetching and mutations for agent creation and execution.
 */

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
    createWorkflow,
    getWorkflowPlan,
    modifyPlan,
    approvePlan,
    provideCredentials,
    createAgentFromWorkflow,
    getWorkflowStatus,
    listUserAgents,
    executeAgent,
    getAgentDetails,
    processComments,
    updateAgent,
    deleteAgent,
    type CredentialsRequest,
    type CreateDirectAgentRequest,
} from "@/lib/api/agent_factory";

// Query Keys
export const agentKeys = {
    all: ["agents"] as const,
    lists: () => [...agentKeys.all, "list"] as const,
    list: (userId?: string) => [...agentKeys.lists(), userId] as const,
    details: () => [...agentKeys.all, "detail"] as const,
    detail: (id: string) => [...agentKeys.details(), id] as const,
    workflows: () => [...agentKeys.all, "workflows"] as const,
    workflow: (id: string) => [...agentKeys.workflows(), id] as const,
    workflowPlan: (id: string) => [...agentKeys.workflow(id), "plan"] as const,
    workflowStatus: (id: string) => [...agentKeys.workflow(id), "status"] as const,
};

/**
 * Hook to list all user agents
 */
export function useAgents(userId?: string) {
    return useQuery({
        queryKey: agentKeys.list(userId),
        queryFn: () => {
            console.log("useAgents: Fetching agents for userId =", userId);
            return listUserAgents(userId);
        },
        enabled: !!userId, // Only fetch if userId is provided
        staleTime: 10000, // 10 seconds (reduced for faster updates)
        refetchOnWindowFocus: true, // Refetch when window gains focus
        refetchOnMount: true, // Always refetch when component mounts
    });
}

/**
 * Hook to get agent details
 */
export function useAgent(agentId: string, enabled: boolean = true) {
    return useQuery({
        queryKey: agentKeys.detail(agentId),
        queryFn: () => getAgentDetails(agentId),
        enabled: enabled && !!agentId,
        staleTime: 60000, // 1 minute
    });
}

/**
 * Hook to get workflow plan
 */
export function useWorkflowPlan(workflowId: string | null, enabled: boolean = true) {
    return useQuery({
        queryKey: workflowId ? agentKeys.workflowPlan(workflowId) : ["workflow-plan", null],
        queryFn: () => getWorkflowPlan(workflowId!),
        enabled: enabled && !!workflowId,
        staleTime: 0, // Always fetch fresh plan
    });
}

/**
 * Hook to get workflow status
 */
export function useWorkflowStatus(workflowId: string | null, enabled: boolean = true) {
    return useQuery({
        queryKey: workflowId ? agentKeys.workflowStatus(workflowId) : ["workflow-status", null],
        queryFn: () => getWorkflowStatus(workflowId!),
        enabled: enabled && !!workflowId,
        refetchInterval: 2000, // Poll every 2 seconds when enabled
    });
}

/**
 * Mutation to create a new workflow
 */
export function useCreateWorkflow() {
    const queryClient = useQueryClient();

    return useMutation({
        mutationFn: ({ prompt, userId, sessionId }: { prompt: string; userId?: string; sessionId?: string }) =>
            createWorkflow(prompt, userId, sessionId),
        onSuccess: (data) => {
            // Invalidate workflow queries
            if (data.workflow_id) {
                queryClient.invalidateQueries({ queryKey: agentKeys.workflow(data.workflow_id) });
            }
        },
    });
}

/**
 * Mutation to modify a workflow plan
 */
export function useModifyPlan() {
    const queryClient = useQueryClient();

    return useMutation({
        mutationFn: ({
            workflowId,
            modifications,
            userId,
        }: {
            workflowId: string;
            modifications: {
                description?: string;
                tools?: any[];
                sub_agents?: any[];
                capabilities?: string[];
            };
            userId?: string;
        }) => modifyPlan(workflowId, modifications, userId),
        onSuccess: (data, variables) => {
            // Invalidate workflow plan query
            queryClient.invalidateQueries({ queryKey: agentKeys.workflowPlan(variables.workflowId) });
        },
    });
}

/**
 * Mutation to process comments and regenerate plan
 */
export function useProcessComments() {
    const queryClient = useQueryClient();

    return useMutation({
        mutationFn: ({
            workflowId,
            comments,
            userId,
        }: {
            workflowId: string;
            comments: Array<{ targetId: string; text: string; timestamp?: string }>;
            userId?: string;
        }) => processComments(workflowId, comments, userId),
        onSuccess: (data, variables) => {
            // Invalidate workflow plan query to show updated plan
            queryClient.invalidateQueries({ queryKey: agentKeys.workflowPlan(variables.workflowId) });
        },
    });
}

/**
 * Mutation to approve a workflow plan
 */
export function useApprovePlan() {
    const queryClient = useQueryClient();

    return useMutation({
        mutationFn: ({ workflowId, userId }: { workflowId: string; userId?: string }) => 
            approvePlan(workflowId, userId),
        onSuccess: (data, variables) => {
            // Invalidate workflow queries
            queryClient.invalidateQueries({ queryKey: agentKeys.workflow(variables.workflowId) });
        },
    });
}

/**
 * Mutation to provide credentials
 */
export function useProvideCredentials() {
    const queryClient = useQueryClient();

    return useMutation({
        mutationFn: ({
            workflowId,
            credentials,
            userId,
        }: {
            workflowId: string;
            credentials: CredentialsRequest;
            userId?: string;
        }) => provideCredentials(workflowId, credentials, userId),
        onSuccess: (data, variables) => {
            // Invalidate workflow queries
            queryClient.invalidateQueries({ queryKey: agentKeys.workflow(variables.workflowId) });
        },
    });
}

/**
 * Mutation to create agent from workflow
 */
export function useCreateAgent() {
    const queryClient = useQueryClient();

    return useMutation({
        mutationFn: ({ workflowId, enableCitations, userId }: { workflowId: string; enableCitations?: boolean; userId?: string }) =>
            createAgentFromWorkflow(workflowId, enableCitations, userId),
        onSuccess: (data) => {
            console.log("useCreateAgent: Agent created successfully", data);
            // Invalidate all agent list queries (for all users, since we don't know which user created it)
            queryClient.invalidateQueries({ queryKey: agentKeys.lists() });
            // Also invalidate the specific user's list if we have userId
            if (data.agent?.created_by) {
                queryClient.invalidateQueries({ queryKey: agentKeys.list(data.agent.created_by) });
            }
            // Invalidate workflow queries
            if (data.workflow_id) {
                queryClient.invalidateQueries({ queryKey: agentKeys.workflow(data.workflow_id) });
            }
            // Add new agent to cache
            if (data.agent_id) {
                queryClient.setQueryData(agentKeys.detail(data.agent_id), data.agent);
            }
        },
    });
}

/**
 * Mutation to execute an agent
 */
export function useExecuteAgent() {
    const queryClient = useQueryClient();

    return useMutation({
        mutationFn: ({
            agentId,
            task,
            context,
            userId,
            useStaleData,
        }: {
            agentId: string;
            task: string;
            context?: Record<string, any>;
            userId?: string;
            useStaleData?: boolean;
        }) => executeAgent(agentId, task, context, userId, useStaleData),
        onSuccess: (data) => {
            // Invalidate agent details to refresh execution count
            queryClient.invalidateQueries({ queryKey: agentKeys.detail(data.agent_id) });
            // Invalidate agents list to update execution counts
            queryClient.invalidateQueries({ queryKey: agentKeys.lists() });
        },
    });
}

/**
 * Mutation to update an agent
 */
export function useUpdateAgent() {
    const queryClient = useQueryClient();

    return useMutation({
        mutationFn: ({
            agentId,
            request,
            userId,
        }: {
            agentId: string;
            request: CreateDirectAgentRequest;
            userId?: string;
        }) => updateAgent(agentId, request, userId),
        onSuccess: (data, variables) => {
            // Invalidate agent details
            queryClient.invalidateQueries({ queryKey: agentKeys.detail(variables.agentId) });
            // Invalidate agents list
            queryClient.invalidateQueries({ queryKey: agentKeys.lists() });
            // Update agent in cache
            if (data.agent) {
                queryClient.setQueryData(agentKeys.detail(variables.agentId), data.agent);
            }
        },
    });
}

/**
 * Mutation to delete an agent
 */
export function useDeleteAgent() {
    const queryClient = useQueryClient();

    return useMutation({
        mutationFn: ({
            agentId,
            userId,
        }: {
            agentId: string;
            userId?: string;
        }) => deleteAgent(agentId, userId),
        onSuccess: (data, variables) => {
            // Remove agent from cache
            queryClient.removeQueries({ queryKey: agentKeys.detail(variables.agentId) });
            // Invalidate agents list
            queryClient.invalidateQueries({ queryKey: agentKeys.lists() });
        },
    });
}

