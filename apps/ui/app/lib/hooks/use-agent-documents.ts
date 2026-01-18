/**
 * React hooks for managing agent documents using TanStack Query.
 */

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  uploadAgentDocument,
  listAgentDocuments,
  deleteAgentDocument,
  type AgentDocument,
} from "@/lib/api/agent-documents";

/**
 * Hook to fetch documents for an agent
 */
export function useAgentDocuments(agentId: string | null) {
  return useQuery<AgentDocument[]>({
    queryKey: ["agent-documents", agentId],
    queryFn: () => {
      if (!agentId) throw new Error("Agent ID is required");
      return listAgentDocuments(agentId);
    },
    enabled: !!agentId,
    staleTime: 30000, // Consider data stale after 30 seconds
  });
}

/**
 * Hook to upload a document to an agent's knowledge base
 */
export function useUploadAgentDocument() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ 
      file, 
      agentId, 
      documentId, 
      sessionId, 
      userId 
    }: { 
      file: File; 
      agentId: string; 
      documentId?: string;
      sessionId?: string;
      userId?: string;
    }) =>
      uploadAgentDocument(file, agentId, documentId, sessionId, userId),
    onSuccess: (_, variables) => {
      // Invalidate and refetch agent documents
      queryClient.invalidateQueries({ queryKey: ["agent-documents", variables.agentId] });
    },
  });
}

/**
 * Hook to delete a document from an agent's knowledge base
 */
export function useDeleteAgentDocument() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ documentId, agentId }: { documentId: string; agentId: string }) =>
      deleteAgentDocument(documentId),
    onSuccess: (_, variables) => {
      // Invalidate and refetch agent documents
      queryClient.invalidateQueries({ queryKey: ["agent-documents", variables.agentId] });
    },
  });
}

